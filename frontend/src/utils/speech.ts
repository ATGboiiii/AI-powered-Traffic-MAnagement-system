export type AnnouncementStatus =
  | "idle"
  | "speaking"
  | "spoken"
  | "muted"
  | "unsupported";

export function isSpeechSupported(): boolean {
  return typeof window !== "undefined" && "speechSynthesis" in window;
}

export function speakAnnouncement(
  text: string,
  enabled: boolean,
  onStatusChange?: (status: AnnouncementStatus) => void
): AnnouncementStatus {
  if (!enabled) {
    onStatusChange?.("muted");
    return "muted";
  }

  if (!isSpeechSupported()) {
    onStatusChange?.("unsupported");
    return "unsupported";
  }

  try {
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.rate = 1.0;
    utterance.pitch = 1.0;
    utterance.onstart = () => onStatusChange?.("speaking");
    utterance.onend = () => onStatusChange?.("spoken");
    utterance.onerror = () => onStatusChange?.("idle");
    window.speechSynthesis.speak(utterance);
    onStatusChange?.("speaking");
    return "speaking";
  } catch {
    onStatusChange?.("idle");
    return "idle";
  }
}

export function stopSpeech(): void {
  if (isSpeechSupported()) {
    window.speechSynthesis.cancel();
  }
}
