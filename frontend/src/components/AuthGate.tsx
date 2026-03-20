"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { KanbanBoard } from "@/components/KanbanBoard";
import { LoginForm } from "@/components/LoginForm";
import {
  AUTH_STORAGE_KEY,
  AUTH_USERNAME_KEY,
  MVP_USERNAME,
  isValidCredentialPair,
} from "@/lib/auth";
import { fetchBoard, saveBoard, sendAIChat, type AIChatMessage } from "@/lib/api";
import type { BoardData } from "@/lib/kanban";

// L4: generate a stable client-side ID for each message so React has a reliable key.
let _msgCounter = 0;
const nextMsgId = () => `msg-${++_msgCounter}`;

export const AuthGate = () => {
  const [isReady, setIsReady] = useState(false);
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [username, setUsername] = useState<string | null>(null);
  const [board, setBoard] = useState<BoardData | null>(null);
  const [isLoadingBoard, setIsLoadingBoard] = useState(false);
  const [boardError, setBoardError] = useState<string | null>(null);
  const [pendingSaves, setPendingSaves] = useState(0);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [chatMessages, setChatMessages] = useState<AIChatMessage[]>([]);
  const [isAIThinking, setIsAIThinking] = useState(false);
  const [aiError, setAIError] = useState<string | null>(null);
  const latestSaveIdRef = useRef(0);

  useEffect(() => {
    const savedState = window.localStorage.getItem(AUTH_STORAGE_KEY);
    const savedUser = window.localStorage.getItem(AUTH_USERNAME_KEY) ?? MVP_USERNAME;
    setIsAuthenticated(savedState === "true");
    setUsername(savedUser);
    setIsReady(true);
  }, []);

  useEffect(() => {
    const loadBoard = async () => {
      if (!isAuthenticated || !username) {
        return;
      }
      setIsLoadingBoard(true);
      setBoardError(null);
      try {
        const loadedBoard = await fetchBoard(username);
        setBoard(loadedBoard);
      } catch {
        setBoardError("Unable to load board. Try again.");
      } finally {
        setIsLoadingBoard(false);
      }
    };

    loadBoard();
  }, [isAuthenticated, username]);

  const handleLogin = (username: string, password: string) => {
    const ok = isValidCredentialPair(username, password);
    if (!ok) {
      return false;
    }
    window.localStorage.setItem(AUTH_STORAGE_KEY, "true");
    window.localStorage.setItem(AUTH_USERNAME_KEY, username);
    setIsAuthenticated(true);
    setUsername(username);
    return true;
  };

  const handleLogout = () => {
    window.localStorage.removeItem(AUTH_STORAGE_KEY);
    window.localStorage.removeItem(AUTH_USERNAME_KEY);
    setIsAuthenticated(false);
    setUsername(null);
    setBoard(null);
    setBoardError(null);
    setSaveError(null);
    setPendingSaves(0);
    setChatMessages([]);
    setAIError(null);
    setIsAIThinking(false);
  };

  const handleBoardChange = async (nextBoard: BoardData) => {
    if (!username) {
      return;
    }
    setBoard(nextBoard);
    setSaveError(null);
    const saveId = latestSaveIdRef.current + 1;
    latestSaveIdRef.current = saveId;
    setPendingSaves((count) => count + 1);
    try {
      await saveBoard(username, nextBoard);
    } catch {
      if (saveId === latestSaveIdRef.current) {
        setSaveError("Unable to save changes.");
      }
    } finally {
      setPendingSaves((count) => Math.max(0, count - 1));
    }
  };

  const handleRetryLoad = async () => {
    if (!username) {
      return;
    }
    setBoardError(null);
    setIsLoadingBoard(true);
    try {
      const loadedBoard = await fetchBoard(username);
      setBoard(loadedBoard);
    } catch {
      setBoardError("Unable to load board. Try again.");
    } finally {
      setIsLoadingBoard(false);
    }
  };

  const handleSendChatMessage = async (message: string) => {
    if (!username) {
      return;
    }
    const userMessage: AIChatMessage = {
      clientId: nextMsgId(),
      role: "user",
      content: message,
    };
    setChatMessages((prev) => [...prev, userMessage]);
    setAIError(null);
    setIsAIThinking(true);

    try {
      const result = await sendAIChat(username, message, chatMessages);
      setChatMessages((prev) => [
        ...prev,
        { clientId: nextMsgId(), role: "assistant", content: result.reply },
      ]);
      if (result.board_updated) {
        setBoard(result.board);
      }
    } catch (error) {
      const messageText =
        error instanceof Error && error.message
          ? error.message
          : "Unable to get AI response.";
      setAIError(messageText);
      setChatMessages((prev) => [
        ...prev,
        { clientId: nextMsgId(), role: "assistant", content: messageText },
      ]);
    } finally {
      setIsAIThinking(false);
    }
  };

  // L5: memoize the board reference so KanbanBoard's useEffect doesn't fire on
  // every AuthGate render cycle when the board object itself hasn't changed.
  const stableBoard = useMemo(() => board, [board]);

  if (!isReady) {
    return null;
  }

  if (!isAuthenticated) {
    return <LoginForm onLogin={handleLogin} />;
  }

  if (isLoadingBoard || !stableBoard) {
    return (
      <main className="mx-auto flex min-h-screen w-full max-w-xl items-center px-6 py-12">
        <section className="w-full rounded-3xl border border-[var(--stroke)] bg-white p-8 shadow-[var(--shadow)]">
          <h1 className="font-display text-2xl font-semibold text-[var(--navy-dark)]">
            Loading board
          </h1>
          {boardError ? (
            <div className="mt-4 space-y-3">
              <p className="text-sm font-medium text-[var(--secondary-purple)]">
                {boardError}
              </p>
              <button
                type="button"
                onClick={handleRetryLoad}
                className="rounded-full bg-[var(--secondary-purple)] px-4 py-2 text-xs font-semibold uppercase tracking-[0.2em] text-white"
              >
                Retry
              </button>
            </div>
          ) : (
            <p className="mt-3 text-sm text-[var(--gray-text)]">
              Fetching your project board from the backend API.
            </p>
          )}
        </section>
      </main>
    );
  }

  return (
    <KanbanBoard
      initialBoard={stableBoard}
      onBoardChange={handleBoardChange}
      onLogout={handleLogout}
      isSaving={pendingSaves > 0}
      saveError={saveError}
      chatMessages={chatMessages}
      onSendChatMessage={handleSendChatMessage}
      isAIThinking={isAIThinking}
      aiError={aiError}
    />
  );
};
