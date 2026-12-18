import { useEffect, useState, useRef } from "react";
import { api, type Reply, type Registry } from "./api";
type Chat = {
  id?: string;
  turns: (
    | { question: string; reply: Reply; failure?: never }
    | {
        question: string;
        reply?: never;
        failure: { message: string; model: string };
      }
  )[];
  draft: string;
};
const blank: Chat = { turns: [], draft: "" };
export function useWorkspace() {
  const [registry, register] = useState<Registry>();
  const [model, select] = useState("");
  const [problem, fail] = useState("");
  const [checking, check] = useState(true);
  const [error, report] = useState("");
  const [history, save] = useState<Chat[]>([]);
  const [chat, set] = useState(blank);
  const [busy, lock] = useState("");
  const gate = useRef(false);
  async function connect() {
    check(true);
    report("");
    fail("");
    try {
      const reg = await api.models();
      register(reg);
      select((m) => m || reg.default);
      const health = await api.health();
      if (
        health.status !== "ready" ||
        health.mock !== reg.mock ||
        health.live !== reg.live
      )
        throw new Error("Backend changed. Reconnect before sending.");
      if (!reg.mock && !reg.live)
        fail(
          "Live inference is disabled. Ask the owner to start a live session.",
        );
    } catch (e) {
      fail((e as Error).message);
    } finally {
      check(false);
    }
  }
  useEffect(() => {
    void connect();
  }, []);
  function switchTo(c: Chat) {
    report("");
    set(c);
  }
  async function perform(action: "send" | "new" | "clear", retry?: string) {
    if (gate.current) return;
    const question = retry ?? chat.draft.trim();
    if (
      action === "send" &&
      (!question ||
        problem ||
        checking ||
        !registry?.models.some((m) => m.id === model && m.available))
    )
      return;
    gate.current = true;
    if (retry) set({ ...chat, draft: retry });
    lock(action);
    report("");
    try {
      if (action === "new") {
        switchTo({ ...blank, id: (await api.create()).conversation_id });
      } else if (action === "clear") {
        if (chat.id) await api.clear(chat.id);
        save((list) => list.filter((c) => c.id !== chat.id));
        switchTo(blank);
      } else {
        const reply = await api.chat(question, model, chat.id);
        if (
          (chat.id && reply.conversation_id !== chat.id) ||
          reply.model !== model ||
          !reply.conversation_id ||
          !Array.isArray(reply.data) ||
          !reply.metadata
        )
          throw new Error(
            "Unexpected response. Check the API and start a new chat.",
          );
        const updated = {
          id: reply.conversation_id,
          draft: "",
          turns: [...chat.turns, { question, reply }],
        };
        set(updated);
        save((list) => [updated, ...list.filter((c) => c.id !== updated.id)]);
      }
    } catch (e) {
      if (action !== "send") report((e as Error).message);
      else {
        const updated: Chat = {
          id: chat.id ?? crypto.randomUUID(),
          draft: "",
          turns: [
            ...chat.turns,
            { question, failure: { message: (e as Error).message, model } },
          ],
        };
        set(updated);
        save((list) => [updated, ...list.filter((c) => c.id !== updated.id)]);
      }
    } finally {
      gate.current = false;
      lock("");
    }
  }
  return {
    model,
    select,
    registry,
    problem,
    checking,
    connect,
    error,
    history,
    chat,
    busy,
    perform,
    switchTo,
    draft: (draft: string) => set({ ...chat, draft }),
  };
}
