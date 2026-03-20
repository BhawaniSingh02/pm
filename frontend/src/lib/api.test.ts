import { fetchBoard, saveBoard, sendAIChat } from "@/lib/api";

describe("api client", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("loads board data", async () => {
    const mockBoard = { columns: [], cards: {} };
    vi.spyOn(global, "fetch").mockResolvedValue(
      new Response(JSON.stringify(mockBoard), { status: 200 })
    );

    const result = await fetchBoard("user");
    expect(result).toEqual(mockBoard);
  });

  it("throws when board load fails", async () => {
    vi.spyOn(global, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ detail: "err" }), { status: 500 })
    );

    await expect(fetchBoard("user")).rejects.toThrow("Failed to load board.");
  });

  it("saves board data", async () => {
    const payload = { columns: [], cards: {} };
    vi.spyOn(global, "fetch").mockResolvedValue(
      new Response(JSON.stringify(payload), { status: 200 })
    );

    const result = await saveBoard("user", payload);
    expect(result).toEqual(payload);
  });

  it("sends AI chat and returns structured result", async () => {
    const payload = {
      reply: "Done.",
      board_updated: false,
      board: { columns: [], cards: {} },
    };
    vi.spyOn(global, "fetch").mockResolvedValue(
      new Response(JSON.stringify(payload), { status: 200 })
    );

    const result = await sendAIChat("user", "hello", []);
    expect(result.reply).toBe("Done.");
    expect(result.board_updated).toBe(false);
  });

  it("surfaces backend error detail for AI chat", async () => {
    vi.spyOn(global, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ detail: "OPENROUTER_API_KEY is not configured." }), {
        status: 502,
      })
    );

    // M8: 5xx errors are prefixed with "AI service error —" for clarity.
    await expect(sendAIChat("user", "hello", [])).rejects.toThrow(
      "AI service error"
    );
  });

  it("surfaces rate limit error for AI chat 429", async () => {
    vi.spyOn(global, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ detail: "Too many requests." }), { status: 429 })
    );

    await expect(sendAIChat("user", "hello", [])).rejects.toThrow("Rate limit reached");
  });
});
