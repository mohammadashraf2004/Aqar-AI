import { GLView, type ExpoWebGLRenderingContext } from "expo-gl";
// SDK 54 moved the file API to a File/Directory class API; the download-to-cache
// dance below is still the legacy one, which now lives behind /legacy.
import * as FileSystem from "expo-file-system/legacy";
import { Renderer } from "expo-three";
import { useRef, useState } from "react";
import { View } from "react-native";
import { Gesture, GestureDetector } from "react-native-gesture-handler";
import * as THREE from "three";
import { GLTFLoader } from "three-stdlib";

import { EmptyState } from "./states";
import { Muted, Skeleton } from "./ui";

type Status = "loading" | "ready" | "error";

/** Renders a GLB/GLTF from `url` (= UnitDetailOut.visualization.model_url). */
export function Unit3DViewer({ url }: { url: string }) {
  const [status, setStatus] = useState<Status>("loading");
  const cam = useRef<THREE.PerspectiveCamera | null>(null);
  const target = useRef(new THREE.Vector3());
  // spherical camera state around `target`
  const sph = useRef({ radius: 4, theta: Math.PI / 4, phi: Math.PI / 3 });
  const start = useRef({ theta: 0, phi: 0, radius: 4 });

  function apply() {
    const c = cam.current;
    if (!c) return;
    const s = sph.current;
    s.phi = Math.max(0.15, Math.min(Math.PI - 0.15, s.phi));
    s.radius = Math.max(0.5, Math.min(60, s.radius));
    c.position.set(
      target.current.x + s.radius * Math.sin(s.phi) * Math.sin(s.theta),
      target.current.y + s.radius * Math.cos(s.phi),
      target.current.z + s.radius * Math.sin(s.phi) * Math.cos(s.theta),
    );
    c.lookAt(target.current);
  }

  const orbit = Gesture.Pan()
    .onStart(() => {
      start.current.theta = sph.current.theta;
      start.current.phi = sph.current.phi;
    })
    .onUpdate((e) => {
      sph.current.theta = start.current.theta - e.translationX * 0.01;
      sph.current.phi = start.current.phi - e.translationY * 0.01;
      apply();
    });

  const pinch = Gesture.Pinch()
    .onStart(() => {
      start.current.radius = sph.current.radius;
    })
    .onUpdate((e) => {
      sph.current.radius = start.current.radius / Math.max(0.1, e.scale);
      apply();
    });

  async function onContextCreate(gl: ExpoWebGLRenderingContext) {
    try {
      const renderer = new Renderer({ gl });
      renderer.setSize(gl.drawingBufferWidth, gl.drawingBufferHeight);
      renderer.setClearColor(0x0b0f19, 1);

      const scene = new THREE.Scene();
      const camera = new THREE.PerspectiveCamera(
        50,
        gl.drawingBufferWidth / gl.drawingBufferHeight,
        0.01,
        1000,
      );
      cam.current = camera;

      scene.add(new THREE.AmbientLight(0xffffff, 0.9));
      const dir = new THREE.DirectionalLight(0xffffff, 1.1);
      dir.position.set(5, 10, 7);
      scene.add(dir);

      // remote URL -> local cache file (RN GLTFLoader can't stream a remote URL)
      const name = url.split("/").pop() ?? "model.glb";
      const local = `${FileSystem.cacheDirectory ?? ""}3d-${hash(url)}-${name}`;
      const info = await FileSystem.getInfoAsync(local);
      if (!info.exists) await FileSystem.downloadAsync(url, local);

      const gltf = await new GLTFLoader().loadAsync(local);
      const model = gltf.scene;

      const box = new THREE.Box3().setFromObject(model);
      const size = box.getSize(new THREE.Vector3());
      const center = box.getCenter(new THREE.Vector3());
      model.position.sub(center);
      target.current.set(0, 0, 0);
      const maxDim = Math.max(size.x, size.y, size.z) || 1;
      sph.current.radius = (maxDim / (2 * Math.tan((Math.PI * 50) / 360))) * 1.6;
      scene.add(model);
      apply();
      setStatus("ready");

      const loop = () => {
        requestAnimationFrame(loop);
        renderer.render(scene, camera);
        gl.endFrameEXP();
      };
      loop();
    } catch {
      setStatus("error");
    }
  }

  if (status === "error") {
    return <EmptyState title="Couldn't load the 3D model" subtitle="Try again later." />;
  }
  return (
    <View className="flex-1">
      <GestureDetector gesture={Gesture.Simultaneous(orbit, pinch)}>
        <GLView style={{ flex: 1 }} onContextCreate={onContextCreate} />
      </GestureDetector>
      {status === "loading" && (
        <View className="absolute inset-0 items-center justify-center">
          <Skeleton className="h-full w-full" />
          <Muted className="absolute text-xs">Loading 3D…</Muted>
        </View>
      )}
    </View>
  );
}

function hash(s: string): string {
  let h = 0;
  for (let i = 0; i < s.length; i++) h = (Math.imul(31, h) + s.charCodeAt(i)) | 0;
  return (h >>> 0).toString(36);
}
