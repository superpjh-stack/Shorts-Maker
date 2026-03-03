import { create } from "zustand";

export type BeeState = "idle" | "flying" | "hovering" | "dancing" | "falling";
export type FlowerStatus = "pending" | "active" | "done" | "error";

interface JobAnimationData {
  currentStep: number;
  beeState: BeeState;
  flowerStatuses: FlowerStatus[];
  errorMessage?: string;
  targetPosition: { x: number; y: number };
}

interface BeeAnimationState {
  animations: Record<string, JobAnimationData>;
  moveBeeTo: (jobId: string, index: number) => void;
  setBeeState: (jobId: string, state: BeeState) => void;
  setFlowerDone: (jobId: string, index: number) => void;
  setFlowerError: (jobId: string, index: number, message?: string) => void;
  setTargetPosition: (jobId: string, pos: { x: number; y: number }) => void;
  resetAnimation: (jobId: string) => void;
  getAnimationState: (jobId: string) => JobAnimationData;
}

const defaultData = (): JobAnimationData => ({
  currentStep: -1,
  beeState: "idle",
  flowerStatuses: Array(5).fill("pending") as FlowerStatus[],
  targetPosition: { x: 0, y: 0 },
});

// Stable fallback — same reference on every call so useSyncExternalStore
// doesn't see a new snapshot object and trigger an infinite loop.
const EMPTY_ANIMATION_DATA: JobAnimationData = defaultData();

export const useBeeAnimationStore = create<BeeAnimationState>((set, get) => ({
  animations: {},

  moveBeeTo: (jobId, index) =>
    set((s) => {
      const curr = s.animations[jobId] ?? defaultData();
      const statuses = [...curr.flowerStatuses] as FlowerStatus[];
      if (curr.currentStep >= 0) statuses[curr.currentStep] = "done";
      statuses[index] = "active";
      return {
        animations: {
          ...s.animations,
          [jobId]: { ...curr, currentStep: index, beeState: "flying", flowerStatuses: statuses },
        },
      };
    }),

  setBeeState: (jobId, state) =>
    set((s) => ({
      animations: {
        ...s.animations,
        [jobId]: { ...(s.animations[jobId] ?? defaultData()), beeState: state },
      },
    })),

  setFlowerDone: (jobId, index) =>
    set((s) => {
      const curr = s.animations[jobId] ?? defaultData();
      const statuses = [...curr.flowerStatuses] as FlowerStatus[];
      statuses[index] = "done";
      return {
        animations: { ...s.animations, [jobId]: { ...curr, flowerStatuses: statuses } },
      };
    }),

  setFlowerError: (jobId, index, message) =>
    set((s) => {
      const curr = s.animations[jobId] ?? defaultData();
      const statuses = [...curr.flowerStatuses] as FlowerStatus[];
      statuses[index] = "error";
      return {
        animations: {
          ...s.animations,
          [jobId]: {
            ...curr,
            flowerStatuses: statuses,
            beeState: "falling",
            errorMessage: message,
          },
        },
      };
    }),

  setTargetPosition: (jobId, pos) =>
    set((s) => ({
      animations: {
        ...s.animations,
        [jobId]: { ...(s.animations[jobId] ?? defaultData()), targetPosition: pos },
      },
    })),

  resetAnimation: (jobId) =>
    set((s) => ({ animations: { ...s.animations, [jobId]: defaultData() } })),

  getAnimationState: (jobId) => get().animations[jobId] ?? EMPTY_ANIMATION_DATA,
}));
