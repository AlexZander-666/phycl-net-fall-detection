export const simulateWakeWord = (callback: () => void) => {
  const timer = setTimeout(callback, 500);
  return () => clearTimeout(timer);
};

export const playCaregiverCue = (message: string) => {
  console.info(`[Caregiver cue] ${message}`);
};
