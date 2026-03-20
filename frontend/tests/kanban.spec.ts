import { expect, test } from "@playwright/test";

type BoardData = {
  columns: Array<{ id: string; title: string; cardIds: string[] }>;
  cards: Record<string, { id: string; title: string; details: string }>;
};

const mockBoardApi = async (page: import("@playwright/test").Page) => {
  let board: BoardData = {
    columns: [
      { id: "col-backlog", title: "Backlog", cardIds: ["card-1", "card-2"] },
      { id: "col-discovery", title: "Discovery", cardIds: ["card-3"] },
      { id: "col-progress", title: "In Progress", cardIds: ["card-4", "card-5"] },
      { id: "col-review", title: "Review", cardIds: ["card-6"] },
      { id: "col-done", title: "Done", cardIds: ["card-7", "card-8"] },
    ],
    cards: {
      "card-1": {
        id: "card-1",
        title: "Align roadmap themes",
        details: "Draft quarterly themes with impact statements and metrics.",
      },
      "card-2": {
        id: "card-2",
        title: "Gather customer signals",
        details: "Review support tags, sales notes, and churn feedback.",
      },
      "card-3": {
        id: "card-3",
        title: "Prototype analytics view",
        details: "Sketch initial dashboard layout and key drill-downs.",
      },
      "card-4": {
        id: "card-4",
        title: "Refine status language",
        details: "Standardize column labels and tone across the board.",
      },
      "card-5": {
        id: "card-5",
        title: "Design card layout",
        details: "Add hierarchy and spacing for scanning dense lists.",
      },
      "card-6": {
        id: "card-6",
        title: "QA micro-interactions",
        details: "Verify hover, focus, and loading states.",
      },
      "card-7": {
        id: "card-7",
        title: "Ship marketing page",
        details: "Final copy approved and asset pack delivered.",
      },
      "card-8": {
        id: "card-8",
        title: "Close onboarding sprint",
        details: "Document release notes and share internally.",
      },
    },
  };

  await page.route("**/api/board?username=*", async (route) => {
    if (route.request().method() === "GET") {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify(board),
      });
      return;
    }

    if (route.request().method() === "PUT") {
      board = route.request().postDataJSON() as BoardData;
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify(board),
      });
      return;
    }

    await route.fallback();
  });

  await page.route("**/api/ai/chat", async (route) => {
    if (route.request().method() !== "POST") {
      await route.fallback();
      return;
    }

    const body = route.request().postDataJSON() as {
      message: string;
    };

    if (/move|update|rename/i.test(body.message)) {
      const firstColumn = board.columns[0];
      if (firstColumn.cardIds.length > 0) {
        const cardId = firstColumn.cardIds[0];
        board.columns[0] = {
          ...firstColumn,
          cardIds: firstColumn.cardIds.filter((id) => id !== cardId),
        };
        board.columns[3] = {
          ...board.columns[3],
          cardIds: [...board.columns[3].cardIds, cardId],
        };
      }
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          reply: "Moved one card from Backlog to Review.",
          board_updated: true,
          board,
        }),
      });
      return;
    }

    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        reply: "No board changes needed.",
        board_updated: false,
        board,
      }),
    });
  });
};

const login = async (page: import("@playwright/test").Page) => {
  await page.getByLabel("Username").fill("user");
  await page.getByLabel("Password").fill("password");
  await page.getByRole("button", { name: /sign in/i }).click();
  await expect(page.getByRole("button", { name: /log out/i })).toBeVisible();
};

test("requires login when loading root", async ({ page }) => {
  await mockBoardApi(page);
  await page.goto("/");
  await expect(page.getByRole("button", { name: /sign in/i })).toBeVisible();
  await expect(page.locator('[data-testid^="column-"]')).toHaveCount(0);
});

test("shows an error for invalid credentials", async ({ page }) => {
  await mockBoardApi(page);
  await page.goto("/");
  await page.getByLabel("Username").fill("wrong");
  await page.getByLabel("Password").fill("wrong");
  await page.getByRole("button", { name: /sign in/i }).click();
  await expect(page.getByText("Invalid username or password.")).toBeVisible();
});

test("logs in and logs out", async ({ page }) => {
  await mockBoardApi(page);
  await page.goto("/");
  await login(page);
  await expect(page.getByRole("heading", { name: "Kanban Studio" })).toBeVisible();
  await expect(page.locator('[data-testid^="column-"]')).toHaveCount(5);
  await page.getByRole("button", { name: /log out/i }).click();
  await expect(page.getByRole("button", { name: /sign in/i })).toBeVisible();
});

test("adds a card to a column", async ({ page }) => {
  await mockBoardApi(page);
  await page.goto("/");
  await login(page);
  const firstColumn = page.locator('[data-testid^="column-"]').first();
  await firstColumn.getByRole("button", { name: /add a card/i }).click();
  await firstColumn.getByPlaceholder("Card title").fill("Playwright card");
  await firstColumn.getByPlaceholder("Details").fill("Added via e2e.");
  await firstColumn.getByRole("button", { name: /add card/i }).click();
  await expect(firstColumn.getByText("Playwright card")).toBeVisible();
});

test("moves a card between columns", async ({ page }) => {
  await mockBoardApi(page);
  await page.goto("/");
  await login(page);
  const card = page.getByTestId("card-card-1");
  const targetColumn = page.getByTestId("column-col-review");
  const cardBox = await card.boundingBox();
  const columnBox = await targetColumn.boundingBox();
  if (!cardBox || !columnBox) {
    throw new Error("Unable to resolve drag coordinates.");
  }

  const startX = cardBox.x + cardBox.width / 2;
  const startY = cardBox.y + cardBox.height / 2;
  const endX = columnBox.x + columnBox.width / 2;
  const endY = columnBox.y + 120;

  await page.evaluate(
    async ({ startX, startY, endX, endY }) => {
      const el = document.elementFromPoint(startX, startY);
      if (!el) throw new Error("No element at drag start position");

      const steps = 20;
      const firePointer = (
        target: Element | Document,
        type: string,
        x: number,
        y: number
      ) =>
        target.dispatchEvent(
          new PointerEvent(type, {
            bubbles: true,
            cancelable: true,
            clientX: x,
            clientY: y,
            pointerId: 1,
            isPrimary: true,
            pressure: type === "pointerup" ? 0 : 0.5,
            pointerType: "mouse",
            button: 0,
            buttons: type === "pointerup" ? 0 : 1,
          })
        );

      firePointer(el, "pointerdown", startX, startY);
      await new Promise((r) => setTimeout(r, 50));

      for (let i = 1; i <= steps; i++) {
        const x = startX + ((endX - startX) * i) / steps;
        const y = startY + ((endY - startY) * i) / steps;
        firePointer(document, "pointermove", x, y);
        await new Promise((r) => setTimeout(r, 10));
      }

      await new Promise((r) => setTimeout(r, 50));
      firePointer(document, "pointerup", endX, endY);
    },
    { startX, startY, endX, endY }
  );

  await expect(targetColumn.getByTestId("card-card-1")).toBeVisible();
});

test("persists board changes across reload", async ({ page }) => {
  await mockBoardApi(page);
  await page.goto("/");
  await login(page);

  const firstColumn = page.locator('[data-testid^="column-"]').first();
  await firstColumn.getByRole("button", { name: /add a card/i }).click();
  await firstColumn.getByPlaceholder("Card title").fill("Persistent card");
  await firstColumn.getByPlaceholder("Details").fill("Should survive reload.");
  await firstColumn.getByRole("button", { name: /add card/i }).click();
  await expect(firstColumn.getByText("Persistent card")).toBeVisible();

  await page.reload();
  await expect(page.getByText("Persistent card")).toBeVisible();
});

test("shows AI chat reply and applies AI board update", async ({ page }) => {
  await mockBoardApi(page);
  await page.goto("/");
  await login(page);

  await page.getByLabel("AI message").fill("move a backlog card to review");
  await page.getByRole("button", { name: /send/i }).click();

  await expect(page.getByText("Moved one card from Backlog to Review.")).toBeVisible();
  const reviewColumn = page.getByTestId("column-col-review");
  await expect(reviewColumn.getByTestId("card-card-1")).toBeVisible();
});
