import { GraduationCap, Timer } from "lucide-react";
import type { Mode } from "../lib/types";
import { Segmented } from "./ui";

export function PracticeMode({ mode, onChange }: { mode: Mode; onChange: (mode: Mode) => void }) {
  return (
    <Segmented
      label="Practice mode"
      value={mode}
      onChange={onChange}
      options={[
        { value: "guided", label: <><GraduationCap className="size-4" /> Practice</> },
        { value: "timed", label: <><Timer className="size-4" /> Test</> },
      ]}
    />
  );
}
