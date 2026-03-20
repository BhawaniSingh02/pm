import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { AuthGate } from "@/components/AuthGate";
import { AUTH_STORAGE_KEY, MVP_PASSWORD, MVP_USERNAME } from "@/lib/auth";

const login = async (username: string, password: string) => {
  await userEvent.type(screen.getByLabelText(/username/i), username);
  await userEvent.type(screen.getByLabelText(/password/i), password);
  await userEvent.click(screen.getByRole("button", { name: /sign in/i }));
};

describe("AuthGate", () => {
  const mockBoard = {
    columns: [{ id: "col-a", title: "A", cardIds: [] }],
    cards: {},
  };

  beforeEach(() => {
    window.localStorage.clear();
    vi.spyOn(global, "fetch").mockResolvedValue(
      new Response(JSON.stringify(mockBoard), { status: 200 })
    );
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("shows login by default", async () => {
    render(<AuthGate />);
    expect(await screen.findByRole("heading", { name: /kanban studio/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /sign in/i })).toBeInTheDocument();
  });

  it("rejects invalid credentials", async () => {
    render(<AuthGate />);
    await screen.findByRole("button", { name: /sign in/i });
    await login("wrong", "credentials");
    expect(screen.getByRole("alert")).toHaveTextContent(/invalid username or password/i);
    expect(screen.getByRole("button", { name: /sign in/i })).toBeInTheDocument();
  });

  it("allows login with valid credentials and can logout", async () => {
    render(<AuthGate />);
    await screen.findByRole("button", { name: /sign in/i });
    await login(MVP_USERNAME, MVP_PASSWORD);

    expect(await screen.findByRole("button", { name: /log out/i })).toBeInTheDocument();
    expect(window.localStorage.getItem(AUTH_STORAGE_KEY)).toBe("true");

    await userEvent.click(screen.getByRole("button", { name: /log out/i }));
    await waitFor(() =>
      expect(screen.getByRole("button", { name: /sign in/i })).toBeInTheDocument()
    );
    expect(window.localStorage.getItem(AUTH_STORAGE_KEY)).toBeNull();
  }, 15000);

  it("restores an existing authenticated session", async () => {
    window.localStorage.setItem(AUTH_STORAGE_KEY, "true");
    render(<AuthGate />);

    expect(await screen.findByRole("button", { name: /log out/i })).toBeInTheDocument();
  });

  it("shows retry state if board load fails", async () => {
    vi.spyOn(global, "fetch").mockResolvedValue(new Response("fail", { status: 500 }));
    render(<AuthGate />);

    await screen.findByRole("button", { name: /sign in/i });
    await login(MVP_USERNAME, MVP_PASSWORD);
    expect(await screen.findByText(/unable to load board/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /retry/i })).toBeInTheDocument();
  });

  it("keeps latest board state when save responses return out of order", async () => {
    vi.restoreAllMocks();
    const saveRequests: Array<{
      payload: string;
      resolve: (value: Response) => void;
    }> = [];
    const startingBoard = {
      columns: [{ id: "col-a", title: "Backlog", cardIds: [] }],
      cards: {},
    };

    vi.spyOn(global, "fetch").mockImplementation((input, init) => {
      const url = String(input);
      const method = init?.method ?? "GET";

      if (url.includes("/api/board") && method === "GET") {
        return Promise.resolve(
          new Response(JSON.stringify(startingBoard), { status: 200 })
        );
      }

      if (url.includes("/api/board") && method === "PUT") {
        return new Promise<Response>((resolve) => {
          saveRequests.push({
            payload: String(init?.body ?? ""),
            resolve,
          });
        });
      }

      return Promise.resolve(new Response("{}", { status: 200 }));
    });

    render(<AuthGate />);
    await screen.findByRole("button", { name: /sign in/i });
    await login(MVP_USERNAME, MVP_PASSWORD);
    const titleInput = await screen.findByLabelText(/column title:/i);

    fireEvent.change(titleInput, { target: { value: "First edit" } });
    fireEvent.change(titleInput, { target: { value: "Final edit" } });
    expect(saveRequests.length).toBeGreaterThanOrEqual(2);

    const first = saveRequests[0];
    const second = saveRequests[1];
    second.resolve(new Response(second.payload, { status: 200 }));
    first.resolve(new Response(first.payload, { status: 200 }));

    await waitFor(() => expect(titleInput).toHaveValue("Final edit"));
  });

  it("shows AI reply and applies board updates from AI", async () => {
    vi.restoreAllMocks();
    const board = {
      columns: [{ id: "col-a", title: "Backlog", cardIds: [] }],
      cards: {},
    };
    vi.spyOn(global, "fetch").mockImplementation((input, init) => {
      const url = String(input);
      const method = init?.method ?? "GET";

      if (url.includes("/api/board") && method === "GET") {
        return Promise.resolve(new Response(JSON.stringify(board), { status: 200 }));
      }
      if (url.includes("/api/ai/chat") && method === "POST") {
        const updatedBoard = {
          columns: [{ id: "col-a", title: "AI Updated", cardIds: [] }],
          cards: {},
        };
        return Promise.resolve(
          new Response(
            JSON.stringify({
              reply: "Updated the board.",
              board_updated: true,
              board: updatedBoard,
            }),
            { status: 200 }
          )
        );
      }
      return Promise.resolve(new Response(JSON.stringify(board), { status: 200 }));
    });

    render(<AuthGate />);
    await screen.findByRole("button", { name: /sign in/i });
    await login(MVP_USERNAME, MVP_PASSWORD);

    await userEvent.type(screen.getByLabelText(/ai message/i), "Please update");
    await userEvent.click(screen.getByRole("button", { name: /send/i }));

    expect(await screen.findByText("Updated the board.")).toBeInTheDocument();
    expect(await screen.findByDisplayValue("AI Updated")).toBeInTheDocument();
  });
});
