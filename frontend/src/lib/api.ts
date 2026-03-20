import type { BoardData } from "@/lib/kanban";

const boardUrl = (username: string) =>
  `/api/board?username=${encodeURIComponent(username)}`;
const aiChatUrl = "/api/ai/chat";

export type AIChatMessage = {
  // L4: stable client-side ID for React key prop (not sent to backend).
  clientId: string;
  role: "user" | "assistant";
  content: string;
};

export type AIChatResult = {
  reply: string;
  board_updated: boolean;
  board: BoardData;
};

// M9: runtime shape assertion — catches corrupt or migrated API responses early.
function assertBoardData(obj: unknown): asserts obj is BoardData {
  if (
    !obj ||
    typeof obj !== "object" ||
    !Array.isArray((obj as Record<string, unknown>).columns) ||
    typeof (obj as Record<string, unknown>).cards !== "object"
  ) {
    throw new Error("Received unexpected board shape from API.");
  }
}

export const fetchBoard = async (username: string): Promise<BoardData> => {
  const response = await fetch(boardUrl(username));
  if (!response.ok) {
    throw new Error("Failed to load board.");
  }
  const data: unknown = await response.json();
  assertBoardData(data);
  return data;
};

export const saveBoard = async (
  username: string,
  board: BoardData
): Promise<BoardData> => {
  const response = await fetch(boardUrl(username), {
    method: "PUT",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(board),
  });
  if (!response.ok) {
    throw new Error("Failed to save board.");
  }
  const data: unknown = await response.json();
  assertBoardData(data);
  return data;
};

type ChatHistoryEntry = { role: "user" | "assistant"; content: string };

export const sendAIChat = async (
  username: string,
  message: string,
  history: ChatHistoryEntry[]
): Promise<AIChatResult> => {
  const response = await fetch(aiChatUrl, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ username, message, history }),
  });
  if (!response.ok) {
    // M8: categorise errors by HTTP status so the UI can show meaningful context.
    let detail = "Unable to get AI response.";
    try {
      const body = (await response.json()) as { detail?: string };
      if (typeof body.detail === "string" && body.detail.trim()) {
        detail = body.detail;
      }
    } catch {
      // Keep fallback detail.
    }
    if (response.status === 429) {
      throw new Error(`Rate limit reached — ${detail}`);
    }
    if (response.status >= 500) {
      throw new Error(`AI service error — ${detail}`);
    }
    throw new Error(detail);
  }
  return (await response.json()) as AIChatResult;
};
