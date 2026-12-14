import Dexie, { type Table } from "dexie";

import type { ChatTurn } from "./chat.svelte";
import type {
  ConversationRepository,
  ConversationListResult,
  ConversationPatch,
  ConversationSummary,
  StoredConversation,
} from "./conversation-repository";

const DATABASE_NAME = "wetvia-chat-history";
const INVALID_RECORD_ERROR = "Stored conversation is corrupt or unsupported.";
const MISSING_RECORD_ERROR = "Stored conversation no longer exists.";

// Version 2 rows keep their inline messages until the first write.
type Header = StoredConversation & { turnIds?: string[] };
type StoredHeader = Omit<Header, "schemaVersion"> & { schemaVersion: 3 };
type TurnRow = { conversationId: string; position: number; turn: ChatTurn };

class WetviaChatDatabase extends Dexie {
  conversations!: Table<StoredConversation | StoredHeader, string>;
  turns!: Table<TurnRow, [string, number]>;

  constructor(name: string) {
    super(name);
    this.version(1).stores({
      conversations: "id, mode, createdAt, updatedAt",
    });
    this.version(2)
      .stores({
        conversations: "id, mode, createdAt, updatedAt",
      })
      .upgrade(async (transaction) => {
        await transaction
          .table("conversations")
          .toCollection()
          .modify((row: unknown) => {
            const migrated = migrateLegacyConversation(row);
            if (migrated && isRecord(row)) {
              Object.assign(row, migrated);
            }
          });
      });
    this.version(3).stores({
      turns: "[conversationId+position], conversationId",
    });
  }
}

/** Dexie-backed IndexedDB adapter; the database opens lazily on first access. */
export class DexieConversationRepository implements ConversationRepository {
  private readonly database: WetviaChatDatabase;

  constructor(databaseName = DATABASE_NAME) {
    this.database = new WetviaChatDatabase(databaseName);
  }

  async list(): Promise<ConversationListResult> {
    const table = this.database.conversations;
    return this.database.transaction("r", table, async () => {
      const rows = (await table.toArray()) as unknown[];
      const conversations: ConversationSummary[] = [];
      let skippedRecords = 0;

      rows.forEach((row) => {
        const parsed = parseHeader(row);
        if (parsed.kind === "valid") {
          conversations.push(toSummary(parsed.conversation));
        } else {
          skippedRecords += 1;
        }
      });

      return {
        conversations,
        skippedRecords,
      };
    });
  }

  async get(id: string): Promise<StoredConversation | undefined> {
    const { conversations, turns } = this.database;
    return this.database.transaction("r", conversations, turns, async () => {
      const row = await conversations.get(id);
      if (row === undefined) return undefined;
      const { turnIds, ...conversation } = readHeader(row, id);
      if (!turnIds) return conversation;
      const records = await turns.bulkGet(
        turnIds.map((_, i) => [id, i] as [string, number]),
      );
      conversation.messages = records.map((record, i) => {
        if (
          !record ||
          !isStoredTurn(record.turn) ||
          record.turn.id !== turnIds[i]
        )
          throw new Error(INVALID_RECORD_ERROR);
        return record.turn;
      });
      return conversation;
    });
  }

  async create(conversation: StoredConversation): Promise<void> {
    assertValidConversation(conversation);
    const { conversations, turns } = this.database;
    await this.database.transaction("rw", conversations, turns, async () => {
      await conversations.add({
        ...(await this.splitMessages(conversation)),
        schemaVersion: 3,
      });
    });
  }

  private async splitMessages(
    row: Header,
  ): Promise<Header & { turnIds: string[] }> {
    if (row.turnIds) return { ...row, turnIds: row.turnIds };
    const turnIds = row.messages.map((turn) => turn.id);
    if (turnIds.length) {
      await this.database.turns.bulkAdd(
        row.messages.map((turn, position) => ({
          conversationId: row.id,
          position,
          turn,
        })),
      );
    }
    return { ...row, messages: [], turnIds };
  }

  async update(
    id: string,
    patch: ConversationPatch,
  ): Promise<ConversationSummary> {
    const { conversations, turns } = this.database;
    return this.database.transaction("rw", conversations, turns, async () => {
      const row = await conversations.get(id);
      if (row === undefined) throw new Error(MISSING_RECORD_ERROR);
      const header = await this.splitMessages(readHeader(row, id));
      if ("turn" in patch) {
        if (!isStoredTurn(patch.turn)) throw new Error(INVALID_RECORD_ERROR);
        let position = header.turnIds.indexOf(patch.turn.id);
        if (position === -1) position = header.turnIds.push(patch.turn.id) - 1;
        await turns.put({ conversationId: id, position, turn: patch.turn });
      } else if ("title" in patch) {
        header.title = patch.title;
      } else {
        header.mode = patch.mode;
        if ("cloudConsentVersion" in patch) {
          header.cloudConsentVersion = patch.cloudConsentVersion;
          header.cloudConsentAt = patch.cloudConsentAt;
        }
      }
      header.updatedAt = patch.updatedAt;
      assertValidConversation(header, id);
      await conversations.put({ ...header, schemaVersion: 3 });
      return toSummary(header);
    });
  }

  async delete(id: string): Promise<void> {
    const { conversations, turns } = this.database;
    await this.database.transaction("rw", conversations, turns, async () => {
      await turns.where("conversationId").equals(id).delete();
      await conversations.delete(id);
    });
  }

  async clear(): Promise<void> {
    const { conversations, turns } = this.database;
    await this.database.transaction("rw", conversations, turns, async () => {
      await turns.clear();
      await conversations.clear();
    });
  }

  close(): void {
    this.database.close();
  }
}

function toSummary(conversation: Header): ConversationSummary {
  const { messages, turnIds, ...summary } = conversation;
  return { ...summary, messageCount: turnIds?.length ?? messages.length };
}

// Older clients must skip split rows instead of treating them as empty chats.
function parseHeader(row: unknown): ParsedConversation {
  if (isRecord(row) && row.schemaVersion === 3 && Array.isArray(row.turnIds))
    return parseConversation({ ...row, schemaVersion: 2 });
  return parseConversation(row);
}

function readHeader(row: unknown, id: string): Header {
  const parsed = parseHeader(row);
  if (parsed.kind !== "valid" || parsed.conversation.id !== id)
    throw new Error(INVALID_RECORD_ERROR);
  return parsed.conversation;
}

type ParsedConversation =
  | { kind: "valid"; conversation: Header }
  | { kind: "corrupt" }
  | { kind: "unsupported" };

function parseConversation(value: unknown): ParsedConversation {
  if (!isRecord(value)) {
    return { kind: "corrupt" };
  }
  if (typeof value.schemaVersion === "number" && value.schemaVersion > 2) {
    return { kind: "unsupported" };
  }
  if (
    value.schemaVersion !== 2 ||
    typeof value.id !== "string" ||
    !value.id ||
    typeof value.title !== "string" ||
    !isConversationMode(value.mode) ||
    !isNullablePositiveInteger(value.cloudConsentVersion) ||
    !isNullableIsoTimestamp(value.cloudConsentAt) ||
    (value.cloudConsentVersion === null) !== (value.cloudConsentAt === null) ||
    !isIsoTimestamp(value.createdAt) ||
    !isIsoTimestamp(value.updatedAt) ||
    !Array.isArray(value.messages) ||
    !value.messages.every(isStoredTurn) ||
    (value.turnIds !== undefined &&
      (value.messages.length !== 0 ||
        !Array.isArray(value.turnIds) ||
        !value.turnIds.every((id) => typeof id === "string")))
  ) {
    return { kind: "corrupt" };
  }
  return {
    kind: "valid",
    conversation: value as unknown as StoredConversation,
  };
}

function migrateLegacyConversation(value: unknown): StoredConversation | null {
  if (
    !isRecord(value) ||
    value.schemaVersion !== 1 ||
    (value.mode !== "backend-default" &&
      value.mode !== "local" &&
      value.mode !== "cloud")
  ) {
    return null;
  }
  const candidate = {
    ...value,
    schemaVersion: 2,
    mode: value.mode === "cloud" ? "cloud" : "local",
    cloudConsentVersion: null,
    cloudConsentAt: null,
  };
  const parsed = parseConversation(candidate);
  return parsed.kind === "valid" ? parsed.conversation : null;
}

function assertValidConversation(
  value: unknown,
  expectedId?: string,
): asserts value is StoredConversation {
  const parsed = parseConversation(value);
  if (
    parsed.kind !== "valid" ||
    (expectedId !== undefined && parsed.conversation.id !== expectedId)
  ) {
    throw new Error(INVALID_RECORD_ERROR);
  }
}

function isStoredTurn(value: unknown): boolean {
  if (!isRecord(value)) {
    return false;
  }
  return (
    typeof value.id === "string" &&
    typeof value.question === "string" &&
    (value.status === "pending" ||
      value.status === "answered" ||
      value.status === "error") &&
    Array.isArray(value.sources) &&
    value.sources.every(isSourceCard) &&
    (value.answer === null || isVerifiedAnswer(value.answer)) &&
    (value.errorMessage === null || typeof value.errorMessage === "string") &&
    (value.result === undefined || isToolResult(value.result))
  );
}

const TOOL_LISTS: Record<string, string> = {
  stappenplan: "stappen",
  documenten: "punten",
  lokale_regels: "treffers",
  loketten: "loketten",
};

function isToolResult(value: unknown): boolean {
  return (
    isRecord(value) &&
    Object.entries(value).every(
      ([key, item]) =>
        key in TOOL_LISTS &&
        isRecord(item) &&
        Array.isArray(item[TOOL_LISTS[key]]),
    )
  );
}

function isSourceCard(value: unknown): boolean {
  if (!isRecord(value) || !isRecord(value.metadata)) {
    return false;
  }
  return (
    typeof value.label === "string" &&
    isUuid(value.chunk_id) &&
    typeof value.tekst === "string" &&
    typeof value.score === "number" &&
    Number.isFinite(value.score) &&
    typeof value.metadata.bwb_id === "string" &&
    typeof value.metadata.regeling_titel === "string" &&
    typeof value.metadata.artikel === "string" &&
    typeof value.metadata.kop_pad === "string" &&
    isHttpUrl(value.metadata.bron_url) &&
    isHttpUrl(value.metadata.toestand_url) &&
    isNullableString(value.metadata.lid) &&
    isNullableString(value.metadata.onderdeel) &&
    isNullableString(value.metadata.opschrift) &&
    isIsoDate(value.metadata.geldig_vanaf) &&
    isNullableIsoDate(value.metadata.geldig_tot) &&
    isLegalStatus(value.metadata.status) &&
    (value.metadata.artikel_status === "geldend" ||
      value.metadata.artikel_status === "vervallen")
  );
}

function isVerifiedAnswer(value: unknown): boolean {
  if (!isRecord(value)) {
    return false;
  }
  return (
    (value.status === "beantwoord" ||
      value.status === "onzeker" ||
      value.status === "buiten_scope") &&
    typeof value.samenvatting === "string" &&
    Array.isArray(value.punten) &&
    value.punten.every(
      (point) =>
        isRecord(point) &&
        typeof point.tekst === "string" &&
        Array.isArray(point.bron_ids) &&
        point.bron_ids.every((id) => typeof id === "string"),
    ) &&
    Array.isArray(value.voorbehouden) &&
    value.voorbehouden.every((item) => typeof item === "string") &&
    Array.isArray(value.vervolgstappen) &&
    value.vervolgstappen.every(
      (step) =>
        isRecord(step) && typeof step.tekst === "string" && isHttpUrl(step.url),
    ) &&
    typeof value.peildatum === "string" &&
    Array.isArray(value.verifier_notes) &&
    value.verifier_notes.every((item) => typeof item === "string")
  );
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isConversationMode(
  value: unknown,
): value is StoredConversation["mode"] {
  return value === "local" || value === "cloud";
}

function isNullablePositiveInteger(value: unknown): value is number | null {
  return (
    value === null ||
    (typeof value === "number" && Number.isInteger(value) && value > 0)
  );
}

function isNullableIsoTimestamp(value: unknown): value is string | null {
  return value === null || isIsoTimestamp(value);
}

function isLegalStatus(value: unknown): boolean {
  return value === "geldend" || value === "toekomstig" || value === "vervallen";
}

function isNullableString(value: unknown): boolean {
  return value === null || typeof value === "string";
}

function isIsoDate(value: unknown): value is string {
  return typeof value === "string" && /^\d{4}-\d{2}-\d{2}$/.test(value);
}

function isNullableIsoDate(value: unknown): boolean {
  return value === null || isIsoDate(value);
}

function isUuid(value: unknown): value is string {
  return (
    typeof value === "string" &&
    /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(
      value,
    )
  );
}

function isHttpUrl(value: unknown): value is string {
  if (typeof value !== "string") {
    return false;
  }
  try {
    const url = new URL(value);
    return url.protocol === "http:" || url.protocol === "https:";
  } catch {
    return false;
  }
}

function isIsoTimestamp(value: unknown): value is string {
  return typeof value === "string" && Number.isFinite(Date.parse(value));
}
