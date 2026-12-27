// A throwaway key for this visit. The real pipeline keeps its key in a private file.
let key: Promise<CryptoKey> | undefined;

async function madeUpId(kind: string, value: string): Promise<string> {
  key ??= crypto.subtle.generateKey({ name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const signed = await crypto.subtle.sign("HMAC", await key, new TextEncoder().encode(`${kind}:${value}`));
  return Array.from(new Uint8Array(signed), (byte) => byte.toString(16).padStart(2, "0")).join("").slice(0, 32);
}

export type Codes = { patient: string; ssn: string; address: string; shift: number };

/** The same method the pipeline uses: a keyed code per kind of ID, and one date shift per patient. */
export async function encode(name: string): Promise<Codes> {
  const [patient, ssn, address, shift] = await Promise.all(
    ["patient", "ssn", "address", "shift"].map((kind) => madeUpId(kind, name.trim().toLowerCase())),
  );
  const days = (parseInt(shift.slice(0, 8), 16) % 365) + 1;
  return { patient, ssn, address, shift: parseInt(shift[8], 16) % 2 ? days : -days };
}

/** Widths of alternating bars and gaps, drawn from the ID so the same patient prints the same code. */
export function bars(code: string): { x: number; width: number }[] {
  let x = 0;
  return [...code].map((digit) => {
    const value = parseInt(digit, 16);
    const bar = { x, width: 1 + (value % 4) };
    x += bar.width + 1 + (value >> 2);
    return bar;
  });
}
