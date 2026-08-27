import { create } from "zustand";

function newId(): string {
  return `sess_${Math.random().toString(36).slice(2, 12)}${Date.now().toString(36)}`;
}

interface SessionState {
  /** Shared across text chat + voice for one conversation (backend spec §34). */
  conversationId: string;
  reset: () => void;
}

export const useConversation = create<SessionState>((set) => ({
  conversationId: newId(),
  reset: () => set({ conversationId: newId() }),
}));
