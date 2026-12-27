import { Slider } from "radix-ui";

type Props = { label: string; value: number; min: number; max: number; onChange: (value: number) => void; describe: string };

export function Drag({ label, value, min, max, onChange, describe }: Props) {
  return (
    <Slider.Root className="slider" value={[value]} min={min} max={max} onValueChange={([v]) => onChange(v)}>
      <Slider.Track className="slider-track" />
      <Slider.Thumb className="slider-thumb" aria-label={label} aria-valuetext={describe} />
    </Slider.Root>
  );
}
