"use client";

import { useEffect, useState } from "react";

export type BeeLayout = "horizontal" | "vertical" | "grid";

export function useBeeLayout(): BeeLayout {
  const [layout, setLayout] = useState<BeeLayout>("horizontal");

  useEffect(() => {
    const update = () => {
      const w = window.innerWidth;
      setLayout(w < 768 ? "vertical" : w < 1024 ? "grid" : "horizontal");
    };
    update();
    window.addEventListener("resize", update);
    return () => window.removeEventListener("resize", update);
  }, []);

  return layout;
}
