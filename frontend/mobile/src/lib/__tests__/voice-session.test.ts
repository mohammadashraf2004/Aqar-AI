import { createVoiceSession, type VoiceCallbacks } from "../voice-session";

jest.mock("@google/genai", () => ({
  GoogleGenAI: class {
    live = { connect: jest.fn() };
  },
  Modality: { AUDIO: "AUDIO" },
}));

jest.mock("../live-config", () => ({ buildLiveConfig: () => ({}) }));

const mockState = { audioSupported: true };
jest.mock("../audio", () => ({
  isAudioSupported: () => mockState.audioSupported,
  MicCapture: class {
    start = jest.fn().mockResolvedValue(undefined);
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

  it("errors out when the device has no Web Audio support", async () => {
    mockState.audioSupported = false;
    const cb = callbacks();

    await createVoiceSession("sess", "ar", cb).start();

    expect(cb.onError).toHaveBeenCalledWith(expect.stringMatching(/web app/i));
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
