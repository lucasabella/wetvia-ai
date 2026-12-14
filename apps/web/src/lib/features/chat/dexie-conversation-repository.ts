import Dexie, { type Table } from "dexie";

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

class WetviaChatDatabase extends Dexie {
  conversations!: Table<StoredConversation, string>;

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
        const parsed = parseConversation(row);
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
    const value: unknown = await this.database.conversations.get(id);
    if (value === undefined) {
      return undefined;
    }
    const parsed = parseConversation(value);
    if (parsed.kind !== "valid" || parsed.conversation.id !== id) {
      throw new Error(INVALID_RECORD_ERROR);
    }
    return parsed.conversation;
  }

  async create(conversation: StoredConversation): Promise<void> {
    assertValidConversation(conversation);
    const table = this.database.conversations;
    await this.database.transaction("rw", table, () =>
      table.add(conversation).then(() => undefined),
    );
  }

  async update(
    id: string,
    patch: ConversationPatch,
  ): Promise<StoredConversation> {
    const table = this.database.conversations;
    return this.database.transaction("rw", table, async () => {
      const current: unknown = await table.get(id);
      if (current === undefined) {
        throw new Error(MISSING_RECORD_ERROR);
      }
      const existing = parseConversation(current);
      if (existing.kind !== "valid" || existing.conversation.id !== id) {
        throw new Error(INVALID_RECORD_ERROR);
      }
      const updated: StoredConversation = {
        ...existing.conversation,
        ...("title" in patch ? { title: patch.title } : {}),
        ...("messages" in patch ? { messages: patch.messages } : {}),
        ...("mode" in patch ? { mode: patch.mode } : {}),
        ...("cloudConsentVersion" in patch
          ? {
              cloudConsentVersion: patch.cloudConsentVersion,
              cloudConsentAt: patch.cloudConsentAt,
            }
          : {}),
        updatedAt: patch.updatedAt,
      };
      assertValidConversation(updated, id);
      await table.put(updated);
      return updated;
    });
  }

  async delete(id: string): Promise<void> {
    await this.database.conversations.delete(id);
  }

  async clear(): Promise<void> {
    await this.database.conversations.clear();
  }

  close(): void {
    this.database.close();
  }
}

function toSummary(conversation: StoredConversation): ConversationSummary {
  const { messages, ...summary } = conversation;
  return { ...summary, messageCount: messages.length };
}

type ParsedConversation =
  | { kind: "valid"; conversation: StoredConversation }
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
    !value.messages.every(isStoredTurn)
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
