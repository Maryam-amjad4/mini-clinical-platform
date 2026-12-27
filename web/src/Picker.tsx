import { Command } from "cmdk";
import { Check, ChevronDown } from "lucide-react";
import { Popover } from "radix-ui";
import { useRef, useState } from "react";
import type { Option } from "./data";

type Props = { label: string; options: Option[]; value: string | null; none?: string; onChange: (code: string | null) => void };

/** Every typed word must appear, in any order. Loose matching surfaces the wrong diagnosis. */
const contains = (text: string, typed: string) =>
  typed.toLowerCase().split(/\s+/).every((word) => text.toLowerCase().includes(word)) ? 1 : 0;

/** A word in the question that opens a list. Long lists can be searched. */
export function Picker({ label, options, value, none, onChange }: Props) {
  const [open, setOpen] = useState(false);
  const list = useRef<HTMLDivElement>(null);
  const chosen = options.find((o) => o.code === value)?.label ?? none ?? "";
  const pick = (code: string | null) => {
    onChange(code);
    setOpen(false);
  };
  const item = "flex cursor-pointer items-start gap-2 px-3 py-2 data-[selected=true]:bg-fall";

  return (
    <Popover.Root open={open} onOpenChange={setOpen}>
      <Popover.Trigger
        aria-label={`${label}: ${chosen}`}
        className="inline-block max-w-full cursor-pointer bg-band px-[0.22em] pt-[0.06em] pb-[0.12em] text-left leading-none hover:bg-fall data-[state=open]:bg-fall"
      >
        {chosen}
        <ChevronDown className="ml-1 inline size-[0.55em]" strokeWidth={3} aria-hidden />
      </Popover.Trigger>
      <Popover.Portal>
        <Popover.Content align="start" sideOffset={8} collisionPadding={12} className="z-10 w-[min(26rem,calc(100vw-1.5rem))] border-2 border-ink bg-band text-ink">
          <Command filter={contains}>
            {options.length > 8 && (
              <Command.Input onValueChange={() => requestAnimationFrame(() => list.current?.scrollTo(0, 0))} placeholder={`Search ${label.toLowerCase()}`} className="w-full border-b-2 border-ink px-3 py-3 outline-none placeholder:text-[#5b606b]" />
            )}
            <Command.List ref={list} className="max-h-72 overflow-y-auto py-1">
              <Command.Empty className="px-3 py-3">No match. Only choices shared by 10 or more patients are listed.</Command.Empty>
              {none && <Command.Item value={none} onSelect={() => pick(null)} className={item}><Tick on={value === null} />{none}</Command.Item>}
              {options.map((o) => (
                <Command.Item key={o.code} value={`${o.label} ${o.code}`} onSelect={() => pick(o.code)} className={item}>
                  <Tick on={o.code === value} />{o.label}
                </Command.Item>
              ))}
            </Command.List>
          </Command>
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  );
}

function Tick({ on }: { on: boolean }) {
  return <Check className={`mt-1 size-4 shrink-0 ${on ? "" : "invisible"}`} strokeWidth={3} aria-hidden />;
}
