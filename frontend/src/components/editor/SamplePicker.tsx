import { useEffect, useState } from "react";
import type { Sample } from "../../types";
import "./SamplePicker.css";

interface SamplePickerProps {
  onSelect: (code: string) => void;
}

export default function SamplePicker({ onSelect }: SamplePickerProps) {
  const [samples, setSamples] = useState<Sample[]>([]);

  useEffect(() => {
    fetch("/api/v1/samples")
      .then((r) => r.json())
      .then(setSamples)
      .catch(console.error);
  }, []);

  const handleChange = async (e: React.ChangeEvent<HTMLSelectElement>) => {
    const id = e.target.value;
    if (!id) return;
    const res = await fetch(`/api/v1/samples/${id}`);
    const data = await res.json();
    if (data.code) onSelect(data.code);
  };

  return (
    <select className="sample-picker" onChange={handleChange} defaultValue="">
      <option value="" disabled>选择预置代码示例...</option>
      {samples.map((s) => (
        <option key={s.id} value={s.id}>{s.name} - {s.description}</option>
      ))}
    </select>
  );
}
