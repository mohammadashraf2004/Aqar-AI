import { createVoiceSession, type VoiceCallbacks } from "../voice-session";

jest.mock("@google/genai/web", () => ({
  GoogleGenAI: class {
    live = { connect: jest.fn() };
  },
  Modality: { AUDIO: "AUDIO" },
}));

jest.mock("../live-config", () => ({ buildLiveConfig: () => ({}) }));

const mockState = { audioSupported: true, micGranted: true };
jest.mock("../audio", () => ({
  isAudioSupported: () => mockState.audioSupported,
  unsupportedReason: () =>
    mockState.audioSupported ? null : "Voice needs the development build of the app.",
  ensureMicPermission: () => Promise.resolve(mockState.micGranted),
  MicCapture: class {
    start = jest.fn().mockResolvedValue(undefined);
    setMuted = jest.fn();
    stop = jest.fn();
  },
  PcmPlayer: class {
    enqueue = jest.fn();
    flush = jest.fn();
    close = jest.fn();
  },
}));

jest.mock("../api", () => ({
  api: {
    voice: {
      config: jest.fn(),
      token: jest.fn(),
      toolCall: jest.fn(),
      transcript: jest.fn().mockResolvedValue(undefined),
      resumption: jest.fn().mockResolvedValue(undefined),
      end: jest.fn().mockResolvedValue(undefined),
    },
  },
}));

const { api: mockApi } = jest.requireMock("../api") as {
  api: {
    voice: {
      config: jest.Mock;
      token: jest.Mock;
      toolCall: jest.Mock;
      transcript: jest.Mock;
      resumption: jest.Mock;
      end: jest.Mock;
    };
  };
};
const voice = mockApi.voice;

function callbacks(): VoiceCallbacks & { states: string[] } {
  const states: string[] = [];
  return {
    states,
    onState: (s) => states.push(s),
    onUserText: jest.fn(),
    onAssistantText: jest.fn(),
    onToolResult: jest.fn(),
    onError: jest.fn(),
  };
}

beforeEach(() => {
  jest.clearAllMocks();
  mockState.audioSupported = true;
  mockState.micGranted = true;
  voice.config.mockResolvedValue({ enabled: true });
});

describe("createVoiceSession", () => {
  it("errors out when voice is disabled on the server", async () => {
    voice.config.mockResolvedValueOnce({ enabled: false });
    const cb = callbacks();

    await createVoiceSession("sess", "ar", cb).start();

    expect(cb.onError).toHaveBeenCalledWith(expect.stringMatching(/enabled/i));
    expect(cb.states).toContain("error");
    expect(voice.token).not.toHaveBeenCalled();
  });

  it("errors out when the device has no audio backend", async () => {
    mockState.audioSupported = false;
    const cb = callbacks();

    await createVoiceSession("sess", "ar", cb).start();

    expect(cb.onError).toHaveBeenCalledWith(expect.stringMatching(/development build/i));
    expect(voice.token).not.toHaveBeenCalled();
  });

  // A token mint opens a billable upstream session, so a declined microphone
  // must stop the flow *before* the request goes out.
  it("does not mint a token when the microphone is denied", async () => {
    mockState.micGranted = false;
    const cb = callbacks();

    await createVoiceSession("sess", "ar", cb).start();

    expect(cb.onError).toHaveBeenCalledWith(expect.stringMatching(/microphone/i));
    expect(cb.states).toContain("error");
    expect(voice.token).not.toHaveBeenCalled();
  });

  it("stop() resets the machine to idle", async () => {
    voice.config.mockResolvedValueOnce({ enabled: false });
    const cb = callbacks();
    const session = createVoiceSession("sess", "ar", cb);
    await session.start();

    session.stop();

    expect(cb.states[cb.states.length - 1]).toBe("idle");
  });
});
