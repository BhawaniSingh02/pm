import clsx from "clsx";
import { useDroppable } from "@dnd-kit/core";
import { SortableContext, verticalListSortingStrategy } from "@dnd-kit/sortable";
import type { Card, Column } from "@/lib/kanban";
import { KanbanCard } from "@/components/KanbanCard";
import { NewCardForm } from "@/components/NewCardForm";

const COLUMN_ACCENT_COLORS = [
  "#209dd7", // blue  – To Do
  "#ecad0a", // yellow – In Progress
  "#753991", // purple – Review
  "#22c55e", // green  – Done
  "#ef4444", // red    – Blocked
];

type KanbanColumnProps = {
  column: Column;
  columnIndex: number;
  cards: Card[];
  onRename: (columnId: string, title: string) => void;
  onAddCard: (columnId: string, title: string, details: string) => void;
  onDeleteCard: (columnId: string, cardId: string) => void;
};

export const KanbanColumn = ({
  column,
  columnIndex,
  cards,
  onRename,
  onAddCard,
  onDeleteCard,
}: KanbanColumnProps) => {
  const { setNodeRef, isOver } = useDroppable({ id: column.id });
  const accentColor = COLUMN_ACCENT_COLORS[columnIndex % COLUMN_ACCENT_COLORS.length];

  return (
    <section
      ref={setNodeRef}
      className={clsx(
        "flex min-h-[400px] flex-col rounded-2xl border border-[var(--stroke)] bg-white p-3 shadow-[0_4px_16px_rgba(3,33,71,0.07)] transition",
        isOver && "ring-2 ring-[var(--accent-yellow)]"
      )}
      data-testid={`column-${column.id}`}
    >
      <div className="mb-3 flex items-center gap-2.5 border-b border-[var(--stroke)] pb-3">
        <div
          className="h-2.5 w-2.5 shrink-0 rounded-full"
          style={{ backgroundColor: accentColor }}
        />
        <input
          value={column.title}
          onChange={(event) => onRename(column.id, event.target.value)}
          className="min-w-0 flex-1 bg-transparent text-sm font-semibold text-[var(--navy-dark)] outline-none"
          maxLength={100}
          aria-label={`Column title: ${column.title}`}
        />
        <span
          className="shrink-0 rounded-full px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-white"
          style={{ backgroundColor: accentColor }}
        >
          {cards.length}
        </span>
      </div>
      <div className="flex flex-1 flex-col gap-2">
        <SortableContext items={column.cardIds} strategy={verticalListSortingStrategy}>
          {cards.map((card) => (
            <KanbanCard
              key={card.id}
              card={card}
              onDelete={(cardId) => onDeleteCard(column.id, cardId)}
            />
          ))}
        </SortableContext>
        {cards.length === 0 && (
          <div className="flex flex-1 items-center justify-center rounded-xl border border-dashed border-[var(--stroke)] px-3 py-5 text-center text-[11px] font-semibold uppercase tracking-[0.15em] text-[var(--gray-text)]">
            Drop here
          </div>
        )}
      </div>
      <NewCardForm
        onAdd={(title, details) => onAddCard(column.id, title, details)}
      />
    </section>
  );
};
