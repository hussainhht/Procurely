import { useState, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  Plus,
  MessagesSquare,
  Database,
  ChartColumn,
  Settings,
  PanelLeft,
  Sun,
  Moon,
  Monitor,
  ArrowUp,
  ArrowUpRight,
  CalendarDays,
  Package,
  Building2,
  ChartNoAxesCombined,
  ChevronDown,
  Layers,
  Trash2,
  FileSearch,
  LoaderCircle,
  CircleHelp,
} from "lucide-react";
import "@fontsource-variable/inter/index.css";
import "@fontsource-variable/newsreader/index.css";
import "./style.css";
import questions from "../questions.json";
import { Mark, Capitol } from "./Brand";
import { Evidence, Results } from "./Results";
import { Panel, Dataset } from "./Panel";
import { Evaluation } from "./Evaluation";
import { useWorkspace } from "./useWorkspace";
import { modelName, type Reply } from "./api";

const icons = [CalendarDays, ChartNoAxesCombined, Package, Building2];
const modes = ["system", "light", "dark"];
const titles = {
  success: "Procurely",
  unsupported: "Outside scope",
  empty: "No results",
  clarify: "Clarification needed",
};
function App() {
  const w = useWorkspace();
  const { chat, busy, registry, model, problem, checking } = w;
  const [theme, setTheme] = useState(
    document.documentElement.dataset.theme || "system",
  );
  const [panel, open] = useState("");
  const [selected, inspect] = useState<Reply>();
  const [collapsed, collapse] = useState(false);
  const input = useRef<HTMLTextAreaElement>(null);
  const latest = useRef<HTMLElement>(null);
  const end = useRef<HTMLDivElement>(null);
  const active = !!chat.turns.length || busy === "send";
  const unavailable = !registry?.models.some(
    (m) => m.id === model && m.available,
  );
  function changeTheme(next: string) {
    setTheme(next);
    document.documentElement.dataset.theme = next;
    try {
      localStorage.setItem("theme", next);
    } catch {
      /* session only */
    }
  }
  function fill(text: string) {
    w.draft(text);
    input.current?.focus();
  }
  useEffect(() => {
    if (busy === "send") end.current?.scrollIntoView({ block: "end" });
    else latest.current?.scrollIntoView({ block: "start" });
  }, [chat.turns, busy, w.error]);
  useEffect(() => {
    function key(e: KeyboardEvent) {
      if (!panel && (e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        input.current?.focus();
      }
    }
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [panel]);
  function start() {
    open("");
    void w.perform("new");
  }
  const links: [string, typeof Database][] = [
    ["Workspace", MessagesSquare],
    ["Dataset", Database],
    ["Evaluation", ChartColumn],
  ];
  const sidebar = (
    <>
      <div className="brand">
        <Mark />
        Procurely
      </div>
      <button className="new" disabled={!!busy} onClick={start}>
        <Plus />
        New chat
      </button>
      <nav>
        {links.map(([name, Icon]) => {
          return (
            <button
              key={name}
              aria-current={name === "Workspace" ? "page" : undefined}
              onClick={() => open(name === "Workspace" ? "" : name)}
            >
              <Icon />
              {name}
            </button>
          );
        })}
      </nav>
      <div className="history">
        <div className="caps">Recent chats</div>
        {w.history.length ? (
          w.history.map((c) => (
            <button
              title={c.turns[0].question}
              disabled={!!busy}
              key={c.id}
              aria-current={c.id === chat.id ? "page" : undefined}
              onClick={() => {
                w.switchTo(c);
                open("");
              }}
            >
              <MessagesSquare />
              <span>{c.turns[0].question}</span>
            </button>
          ))
        ) : (
          <p>History lasts until reload.</p>
        )}
      </div>
      <footer>
        <button onClick={() => open("Settings")}>
          <Settings />
          Settings
        </button>
        <button onClick={() => open("Help & shortcuts")}>
          <CircleHelp />
          Help & shortcuts
        </button>
      </footer>
    </>
  );
  const themeSelect = (
    <div className="themes">
      {[Monitor, Sun, Moon].map((Icon, i) => (
        <button
          key={i}
          title={modes[i] + " theme"}
          aria-label={modes[i] + " theme"}
          aria-pressed={theme === modes[i]}
          onClick={() => changeTheme(modes[i])}
        >
          <Icon />
        </button>
      ))}
    </div>
  );
  const composer = (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        void w.perform("send");
      }}
    >
      <textarea
        rows={2}
        maxLength={1000}
        readOnly={!!busy}
        ref={input}
        value={busy === "send" ? "" : chat.draft}
        aria-label="Question"
        placeholder={
          busy === "send"
            ? "Waiting for the response..."
            : active
              ? "Ask a follow-up question…"
              : "Ask about spending, suppliers, or purchase orders…"
        }
        onChange={(e) => w.draft(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
            e.preventDefault();
            e.currentTarget.form?.requestSubmit();
          }
        }}
      />
      <div className="row">
        <label className="model">
          <Layers />
          {model ? modelName(model) : "Model"}
          <ChevronDown />
          <select
            aria-label="Model"
            disabled={!!busy || !registry}
            value={model}
            onChange={(e) => w.select(e.target.value)}
          >
            {registry?.models.map((m) => (
              <option key={m.id} value={m.id} disabled={!m.available}>
                {modelName(m.id)}
                {!m.available ? " (unavailable)" : ""}
              </option>
            ))}
          </select>
        </label>
        {chat.draft.length > 800 && <small>{chat.draft.length}/1000</small>}
        <button
          aria-label="Send question"
          className="send"
          disabled={
            !chat.draft.trim() || !!busy || checking || !!problem || unavailable
          }
        >
          <ArrowUp />
        </button>
      </div>
    </form>
  );
  const notice = (
    <>
      {(problem || w.error || (!checking && registry && unavailable)) && (
        <div role="alert">
          {w.error || problem || "Choose an available model."}
          {problem && (
            <button disabled={checking} onClick={w.connect}>
              Reconnect
            </button>
          )}
        </div>
      )}
    </>
  );
  return (
    <div className={"shell " + (collapsed ? "collapsed" : "")}>
      <aside>{sidebar}</aside>
      <main>
        <header>
          <button
            aria-label="Toggle navigation"
            onClick={() =>
              matchMedia("(max-width: 860px)").matches
                ? open("Navigation")
                : collapse(!collapsed)
            }
          >
            <PanelLeft />
          </button>
          <strong className="wide">Workspace</strong>
          <strong className="mobile">
            <Mark />
            Procurely
          </strong>
          <div className="spacer" />
          {active && (
            <button
              disabled={!!busy}
              title="Clear chat"
              aria-label="Clear chat"
              onClick={() => open("Clear chat")}
            >
              <Trash2 />
            </button>
          )}
          <button
            className="mobile add"
            disabled={!!busy}
            aria-label="New chat"
            onClick={start}
          >
            <Plus />
          </button>
          <span role="status" className="mode">
            {checking
              ? "Connecting…"
              : problem
                ? "Unavailable"
                : registry?.mock
                  ? "Scripted demo"
                  : null}
          </span>
          {themeSelect}
        </header>
        {!active ? (
          <div className="scroll">
            <div className="welcome">
              <Capitol />
              <h1>What would you like to explore?</h1>
              <button className="coverage" onClick={() => open("Dataset")}>
                <Database />
                California procurement · Jul 2012 – Jun 2015
              </button>
              {composer}
              {notice}
              <div className="suggest">
                <div className="caps">Suggested questions</div>
                {questions.map((text, i) => {
                  const Icon = icons[i];
                  return (
                    <button key={text} onClick={() => fill(text)}>
                      <Icon />
                      {text}
                      <ArrowUpRight />
                    </button>
                  );
                })}
              </div>
            </div>
          </div>
        ) : (
          <>
            <div className="scroll">
              <div className="thread" key={chat.id}>
                {chat.turns.map(({ question, reply: r, failure }, i) =>
                  failure ? (
                    <section
                      key={i}
                      ref={i === chat.turns.length - 1 ? latest : null}
                    >
                      <p className="question">{question}</p>
                      <div className="author">
                        <Mark />
                        Request failed
                      </div>
                      <div className="failure">
                        <small>{modelName(failure.model)}</small>
                        <p
                          role={
                            i === chat.turns.length - 1 ? "alert" : undefined
                          }
                        >
                          {failure.message}
                        </p>
                        <button
                          disabled={!!busy}
                          onClick={() => fill(question)}
                        >
                          Edit question
                        </button>
                        {i === chat.turns.length - 1 && (
                          <button
                            disabled={
                              !!busy ||
                              !!chat.draft ||
                              !!problem ||
                              checking ||
                              unavailable
                            }
                            onClick={() => void w.perform("send", question)}
                          >
                            Retry
                          </button>
                        )}
                      </div>
                    </section>
                  ) : (
                    <section
                      key={i}
                      ref={i === chat.turns.length - 1 ? latest : null}
                    >
                      <p className="question">{question}</p>
                      <div className="author">
                        <Mark />
                        {titles[r.status]}
                      </div>
                      {i > 0 &&
                        !r.metadata.context_used &&
                        chat.turns
                          .slice(0, i)
                          .some(
                            (t) => t.reply && t.reply.status !== "unsupported",
                          ) && (
                          <p>
                            Earlier context was not used. Restate any filters
                            you need.
                          </p>
                        )}
                      <div className="answer">{r.answer}</div>
                      {r.notes.some(
                        (n) =>
                          !chat.turns
                            .slice(0, i)
                            .some((t) => t.reply?.notes.includes(n)),
                      ) && (
                        <details className="quality">
                          <summary>Data quality</summary>
                          {r.notes
                            .filter(
                              (n) =>
                                !chat.turns
                                  .slice(0, i)
                                  .some((t) => t.reply?.notes.includes(n)),
                            )
                            .map((n) => (
                              <p key={n}>{n}</p>
                            ))}
                        </details>
                      )}
                      {r.status === "empty" && (
                        <p>Try a broader period or fewer filters.</p>
                      )}
                      {r.status === "unsupported" && r.mock && (
                        <p>
                          In this demo, use a suggested question or see Help &
                          shortcuts.
                        </p>
                      )}
                      {r.status === "clarify" &&
                        i === chat.turns.length - 1 &&
                        /calendar year/i.test(r.answer) && (
                          <div className="choices">
                            {["Calendar year", "Fiscal year"].map((choice) => (
                              <button
                                key={choice}
                                disabled={!!busy}
                                onClick={() => fill(choice + ".")}
                              >
                                {choice}
                              </button>
                            ))}
                          </div>
                        )}
                      <Results reply={r} />
                      <button
                        className="evidence"
                        onClick={() => {
                          inspect(r);
                          open("Evidence");
                        }}
                      >
                        <FileSearch />
                        {r.query ? "View evidence" : "Response details"}
                      </button>
                    </section>
                  ),
                )}
                {busy === "send" && (
                  <>
                    <p className="question">{chat.draft}</p>
                    <div role="status" className="author">
                      <LoaderCircle className="spin" />
                      Processing question…
                    </div>
                  </>
                )}
                <div ref={end} />
              </div>
            </div>
            <div className="dock">
              {notice}
              {composer}
            </div>
          </>
        )}
        <div className="sr" role="status">
          {chat.turns.at(-1)?.reply?.answer}
        </div>
      </main>
      {panel && (
        <Panel
          key={panel}
          title={panel}
          close={() => {
            inspect(undefined);
            open("");
          }}
        >
          {panel === "Navigation" && <div className="drawer">{sidebar}</div>}
          {panel === "Dataset" && <Dataset />}
          {panel === "Evaluation" && <Evaluation />}
          {panel === "Evidence" && selected && <Evidence reply={selected} />}
          {panel === "Settings" && (
            <>
              <h3>Appearance · {theme}</h3>
              {themeSelect}
              <h3>Connection</h3>
              <p>
                {problem ||
                  (checking
                    ? "Checking…"
                    : registry?.mock
                      ? "Scripted responses. No live inference."
                      : "Live inference enabled.")}
              </p>
              <button onClick={w.connect} disabled={checking || !!busy}>
                Refresh connection
              </button>
              <h3>Conversation memory</h3>
              <p>
                This tab holds chat history until reload. The server remembers
                up to six recent turns and expires idle chats after 30 minutes.
                Restarts or capacity limits can clear context sooner.
              </p>
            </>
          )}
          {panel === "Help & shortcuts" && (
            <>
              <h3>Ask a question</h3>
              <p>
                Choose a suggestion to edit it. Enter sends, Shift + Enter adds
                a line, and Ctrl or ⌘ + K focuses the question. Escape closes
                panels.
              </p>
              {registry?.mock ? (
                <>
                  <h3>Scripted demo examples</h3>
                  <p>
                    Use the exact wording below or the four starting
                    suggestions. Only scripted prompts and built-in guardrails
                    work in demo mode.
                  </p>
                  <p>
                    How many orders in calendar year 2014?
                    <br />
                    What about 2013?
                  </p>
                  <p>
                    IT spending in 2014?
                    <br />
                    Calendar year.
                  </p>
                  <p>Show spending by fiscal year.</p>
                </>
              ) : (
                <p>
                  Specify a calendar or fiscal period. Ask a follow-up to change
                  a filter, or start a new chat to change topics.
                </p>
              )}
              <h3>Check an answer</h3>
              <p>
                Open View evidence for filters, recorded results and
                limitations. Use a new chat to start without earlier filters.
              </p>
            </>
          )}
          {panel === "Clear chat" && (
            <>
              <p>
                Remove this chat from this tab and clear its server memory? This
                cannot be undone.
              </p>
              <button onClick={() => open("")}>Cancel</button>
              <button
                className="danger"
                onClick={() => {
                  open("");
                  void w.perform("clear");
                }}
              >
                Clear chat
              </button>
            </>
          )}
        </Panel>
      )}
    </div>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
