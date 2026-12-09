import { describe, expect, it } from "vitest";
import { serializeCsv } from "./csv";

describe("CSV export", () => {
  it("quotes fields and neutralizes spreadsheet formulas without changing numeric values", () => {
    const csv = serializeCsv([
      { label: '=HYPERLINK("https://example.invalid")', amount: -42, note: 'say "hi"' },
      { label: "  +SUM(A1:A2)", amount: 0, note: null },
    ], ["label", "amount", "note"]);

    expect(csv).toBe(
      '"label","amount","note"\r\n' +
      `"\'=HYPERLINK(""https://example.invalid"")","-42","say ""hi"""\r\n` +
      `"\'  +SUM(A1:A2)","0",""`,
    );
  });
});
