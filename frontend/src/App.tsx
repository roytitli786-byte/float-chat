import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./lib/api/client";
import { ApiError } from "./lib/api/errors";
import type {
  ChatHistoryMessage,
  ChatRequest,
  ChatResponse,
  HealthResponse,
  SyncStatus,
} from "./lib/api/types";
import ChatPanel, { type ChatMessage } from "./components/ChatPanel";
import Header from "./components/Header";
import ResultsPanel from "./components/ResultsPanel";

const WELCOME_MESSAGE: ChatMessage = {
  id: 0,
  role: "assistant",
  content: "Ask a question to explore ARGO float observations across the global ocean.",
};

function toApiError(error: unknown): ApiError {
  if (error instanceof ApiError) return error;
  return new ApiError({
    kind: "network",
    message: error instanceof Error ? error.message : "The request could not be completed.",
    detail: error instanceof Error ? error.message : undefined,
  });
}

function App() {
  const [messages, setMessages] = useState<ChatMessage[]>([WELCOME_MESSAGE]);
  const [draft, setDraft] = useState("");
  const [isSending, setIsSending] = useState(false);
  const [chatError, setChatError] = useState<ApiError | null>(null);
  const [selectedResultId, setSelectedResultId] = useState<number | null>(null);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [syncStatus, setSyncStatus] = useState<SyncStatus | null>(null);
  const [statusError, setStatusError] = useState<ApiError | null>(null);
  const [syncError, setSyncError] = useState<ApiError | null>(null);
  const [isSyncing, setIsSyncing] = useState(false);
  const [maxRows, setMaxRows] = useState(500);
  const requestController = useRef<AbortController | null>(null);
  const requestSequence = useRef(0);
  const nextMessageId = useRef(1);
  const retryRequest = useRef<ChatRequest | null>(null);
  const syncInProgress = useRef(false);

  const refreshStatus = useCallback(async (signal?: AbortSignal) => {
    try {
      const [healthResponse, syncResponse] = await Promise.all([
        api.getHealth({ signal }),
        api.getSyncStatus({ signal }),
      ]);
      setHealth(healthResponse);
      setSyncStatus(syncResponse);
      setStatusError(null);
    } catch (error) {
      if (signal?.aborted) return;
      setStatusError(toApiError(error));
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void refreshStatus(controller.signal);
    const intervalId = window.setInterval(() => void refreshStatus(), 30_000);
    return () => {
      controller.abort();
      window.clearInterval(intervalId);
    };
  }, [refreshStatus]);

  async function sendRequest(request: ChatRequest) {
    const sequence = ++requestSequence.current;
    const controller = new AbortController();
    requestController.current = controller;
    setIsSending(true);
    setChatError(null);
    try {
      const result: ChatResponse = await api.sendChat(request, { signal: controller.signal });
      if (sequence !== requestSequence.current) return;
      const assistantId = nextMessageId.current++;
      setMessages((current) => [
        ...current,
        { id: assistantId, role: "assistant", content: result.answer, result },
      ]);
      setSelectedResultId(assistantId);
      retryRequest.current = null;
    } catch (error) {
      if (sequence !== requestSequence.current) return;
      const parsedError = toApiError(error);
      if (parsedError.kind !== "aborted") setChatError(parsedError);
    } finally {
      if (sequence === requestSequence.current) {
        requestController.current = null;
        setIsSending(false);
      }
    }
  }

  function handleSend(question: string) {
    const message = question.trim();
    if (!message || requestController.current) return;

    const history: ChatHistoryMessage[] = messages
      .filter((entry) => entry.id !== WELCOME_MESSAGE.id)
      .map(({ role, content }) => ({ role, content }));
    const request: ChatRequest = { message, history, max_rows: maxRows };
    const userId = nextMessageId.current++;
    setMessages((current) => [...current, { id: userId, role: "user", content: message }]);
    setDraft("");
    setChatError(null);
    retryRequest.current = request;
    void sendRequest(request);
  }

  function cancelRequest() {
    requestSequence.current += 1;
    requestController.current?.abort();
    requestController.current = null;
    setIsSending(false);
    setChatError(null);
  }

  function newChat() {
    cancelRequest();
    nextMessageId.current = 1;
    setMessages([WELCOME_MESSAGE]);
    setDraft("");
    setSelectedResultId(null);
    setChatError(null);
    retryRequest.current = null;
  }

  function retryLastRequest() {
    const request = retryRequest.current;
    if (request && !requestController.current) void sendRequest(request);
  }

  async function syncNow() {
    if (syncInProgress.current) return;
    syncInProgress.current = true;
    setIsSyncing(true);
    setSyncError(null);
    try {
      await api.syncNow();
      await refreshStatus();
    } catch (error) {
      setSyncError(toApiError(error));
    } finally {
      syncInProgress.current = false;
      setIsSyncing(false);
    }
  }

  const selectedResult = messages.find((message) => message.id === selectedResultId)?.result ?? null;
  const demoMode = import.meta.env.VITE_USE_MOCKS?.toLowerCase() === "true";

  return (
    <div className="app-shell">
      <Header
        demoMode={demoMode}
        online={health ? health.status === "ok" : statusError ? false : null}
        latestObservation={health?.latest_argo_profile_timestamp ?? null}
        syncStatus={syncStatus}
        statusError={statusError}
        syncError={syncError}
        isSyncing={isSyncing}
        maxRows={maxRows}
        onSync={() => void syncNow()}
        onRetryStatus={() => void refreshStatus()}
        onMaxRowsChange={setMaxRows}
      />
      <main className="main-workspace" aria-label="FloatChat workspace">
        <ChatPanel
          messages={messages}
          draft={draft}
          isSending={isSending}
          error={chatError}
          selectedResultId={selectedResultId}
          onDraftChange={setDraft}
          onSend={handleSend}
          onCancel={cancelRequest}
          onNewChat={newChat}
          onSelectResult={setSelectedResultId}
          onRetry={retryLastRequest}
        />
        <ResultsPanel
          key={selectedResultId ?? "no-result"}
          result={selectedResult}
          maxRows={maxRows}
        />
      </main>
      <footer className="app-footer">
        FloatChat · ARGO observations for exploration, not navigation or operational decisions.
      </footer>
    </div>
  );
}

export default App;
