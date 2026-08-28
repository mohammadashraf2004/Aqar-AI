"use client";

import { OrbitControls, Stage, Bounds, useGLTF } from "@react-three/drei";
import { Canvas } from "@react-three/fiber";
import { Suspense } from "react";

function Model({ url }: { url: string }) {
  const { scene } = useGLTF(url);
  return <primitive object={scene} />;
}

/** Lightweight GLB/GLTF preview for the developer portal. */
export function Model3DPreview({ url }: { url: string }) {
  return (
    <div className="h-[420px] w-full overflow-hidden rounded-xl border border-surface-200 bg-[#0b0f19]">
      <Canvas camera={{ position: [3, 2, 4], fov: 45 }}>
        <Suspense fallback={null}>
          <Stage environment="city" intensity={0.5} adjustCamera>
            <Bounds fit clip observe margin={1.2}>
              <Model url={url} />
            </Bounds>
          </Stage>
        </Suspense>
        <OrbitControls makeDefault />
      </Canvas>
    </div>
  );
}
