from pydantic import BaseModel, Field, model_validator


class Card(BaseModel):
    id: str = Field(min_length=1, max_length=100)
    # M5: enforce maximum lengths on user-supplied text fields.
    title: str = Field(min_length=1, max_length=200)
    details: str = Field(max_length=2000)


class Column(BaseModel):
    id: str = Field(min_length=1, max_length=100)
    title: str = Field(min_length=1, max_length=100)
    cardIds: list[str] = Field(default_factory=list)


class BoardData(BaseModel):
    columns: list[Column] = Field(default_factory=list)
    cards: dict[str, Card] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_links(self) -> "BoardData":
        for key, card in self.cards.items():
            if key != card.id:
                raise ValueError("Card map key must match card.id.")

        card_ids = set(self.cards.keys())
        for column in self.columns:
            for card_id in column.cardIds:
                if card_id not in card_ids:
                    raise ValueError("Column cardIds must reference existing cards.")

        return self


class ChatMessage(BaseModel):
    role: str
    content: str

    @model_validator(mode="after")
    def validate_role(self) -> "ChatMessage":
        if self.role not in {"user", "assistant"}:
            raise ValueError("History role must be user or assistant.")
        return self


class AIChatRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    message: str = Field(min_length=1, max_length=2000)
    history: list[ChatMessage] = Field(default_factory=list)


class AIModelResponse(BaseModel):
    reply: str
    board_update: BoardData | None = None


class AIChatResponse(BaseModel):
    reply: str
    board_updated: bool
    board: BoardData
