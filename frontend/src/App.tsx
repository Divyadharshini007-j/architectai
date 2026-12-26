import { useEffect, useState } from 'react';
import { Loader2, Building2, Sparkles, Code2, Database, GitBranch, Users, Layers, Cpu, AlertCircle, CheckCircle, XCircle, Bot } from 'lucide-react';

const API_URL = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000/generate';
const AGENT_URL = API_URL.replace(/\/generate$/, '/agent');
// Diagram previews are rendered by this server. Set VITE_PLANTUML_URL to a self-hosted
// PlantUML server to keep confidential designs off the public plantuml.com.
const PLANTUML_SERVER = (import.meta.env.VITE_PLANTUML_URL || 'https://www.plantuml.com/plantuml').replace(/\/$/, '');
const PLANTUML_HOST = new URL(PLANTUML_SERVER, window.location.href).host;

interface ValidationResult {
  score: number;
  feedback: string;
  missing?: string[];
  missing_actors?: string[];
  missing_cases?: string[];
}

interface AgentStep {
  step: number;
  planner: 'llm' | 'fallback';
  thought: string;
  action: string;
  args: Record<string, unknown>;
  observation: string;
}

interface AgentInfo {
  finished: boolean;
  steps: number;
  max_steps: number;
  summary: string;
  open_issues: Record<string, string[]>;
  trace: AgentStep[];
}

interface GenerateResponse {
  agent?: AgentInfo;
  er_diagram?: string;
  class_diagram?: string;
  sequence_diagram?: string;
  usecase_diagram?: string;
  db_schema?: string;
  tech_stack?: string;
  llm_used?: string;
  source?: string;
  fallback_tabs?: string[];
  api_errors?: string[];
  domain_detected?: string;
  validation?: {
    er_diagram?: ValidationResult;
    class_diagram?: ValidationResult;
    sequence_diagram?: ValidationResult;
    usecase_diagram?: ValidationResult;
    db_schema?: ValidationResult;
    tech_stack?: ValidationResult;
  };
  [key: string]: unknown;
}

const tabs = [
  { id: 'er_diagram', label: 'ER Diagram', icon: GitBranch },
  { id: 'class_diagram', label: 'Class Diagram', icon: Code2 },
  { id: 'sequence_diagram', label: 'Sequence Diagram', icon: Layers },
  { id: 'usecase_diagram', label: 'Use Case Diagram', icon: Users },
  { id: 'db_schema', label: 'DB Schema', icon: Database },
  { id: 'tech_stack', label: 'Tech Stack', icon: Cpu },
];

const DIAGRAM_TABS = ['er_diagram', 'class_diagram', 'sequence_diagram', 'usecase_diagram'];

const llmOptions = [
  { value: 'gemini', label: 'Google Gemini' },
  { value: 'groq', label: 'GPT-OSS 120B (Groq)' },
  { value: 'mistral', label: 'Mistral Small' },
  { value: 'cohere', label: 'Cohere Command-R' },
  { value: 'openrouter', label: 'OpenRouter (free models)' },
];

const llmDisplayName: Record<string, string> = {
  gemini: 'Google Gemini',
  groq: 'GPT-OSS 120B via Groq',
  mistral: 'Mistral Small',
  cohere: 'Cohere Command-R',
  openrouter: 'OpenRouter (free models)',
};

const outputOptions = [
  { value: 'all', label: 'All Outputs (6)' },
  { value: 'er_diagram', label: 'ER Diagram only' },
  { value: 'class_diagram', label: 'Class Diagram only' },
  { value: 'sequence_diagram', label: 'Sequence Diagram only' },
  { value: 'usecase_diagram', label: 'Use Case Diagram only' },
  { value: 'db_schema', label: 'DB Schema only' },
  { value: 'tech_stack', label: 'Tech Stack only' },
];

const sqlDialectOptions = [
  { value: 'postgresql', label: 'PostgreSQL' },
  { value: 'mysql', label: 'MySQL' },
  { value: 'sqlite', label: 'SQLite' },
];

// ─── PlantUML encoding ───────────────────────────────────────────────────────
// The PlantUML server does NOT accept plain btoa(). It expects either
// deflate + its own base64 alphabet, or "~h" + hex. We use deflate when the
// browser supports CompressionStream (short URLs) and fall back to hex.
const PUML_ALPHABET = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-_';

function encodeBytes(data: Uint8Array): string {
  let out = '';
  for (let i = 0; i < data.length; i += 3) {
    const b1 = data[i];
    const b2 = i + 1 < data.length ? data[i + 1] : 0;
    const b3 = i + 2 < data.length ? data[i + 2] : 0;
    out += PUML_ALPHABET[b1 >> 2];
    out += PUML_ALPHABET[((b1 & 0x3) << 4) | (b2 >> 4)];
    out += PUML_ALPHABET[((b2 & 0xf) << 2) | (b3 >> 6)];
    out += PUML_ALPHABET[b3 & 0x3f];
  }
  return out;
}

async function encodePlantUML(text: string): Promise<string> {
  const bytes = new TextEncoder().encode(text);
  if (typeof CompressionStream !== 'undefined') {
    const stream = new Blob([bytes]).stream().pipeThrough(new CompressionStream('deflate-raw'));
    const compressed = new Uint8Array(await new Response(stream).arrayBuffer());
    return encodeBytes(compressed);
  }
  return '~h' + Array.from(bytes).map((b) => b.toString(16).padStart(2, '0')).join('');
}

function PlantUMLPreview({ code }: { code: string }) {
  const [url, setUrl] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let cancelled = false;
    setFailed(false);
    if (!code.trim() || code.startsWith('ERROR')) {
      setUrl(null);
      return;
    }
    // Debounce: the textarea is editable, don't hit the server on every keystroke
    const timer = setTimeout(async () => {
      try {
        const encoded = await encodePlantUML(code);
        if (!cancelled) setUrl(`${PLANTUML_SERVER}/svg/${encoded}`);
      } catch {
        if (!cancelled) setFailed(true);
      }
    }, 600);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [code]);

  if (!code.trim() || code.startsWith('ERROR')) return null;

  return (
    <div className="mt-4">
      <p className="text-xs text-slate-500 mb-2">Rendered preview (via {PLANTUML_HOST}):</p>
      {failed ? (
        <p className="text-xs text-red-400">
          Preview unavailable — the PlantUML code may have a syntax error. Edit it above and the preview will refresh.
        </p>
      ) : url ? (
        <div className="bg-white rounded-xl p-3 overflow-auto max-h-[600px]">
          <img
            src={url}
            alt="Diagram preview"
            className="max-w-full"
            onError={() => setFailed(true)}
          />
        </div>
      ) : (
        <p className="text-xs text-slate-500">Rendering…</p>
      )}
    </div>
  );
}

function ScoreBadge({ score }: { score: number }) {
  const color =
    score >= 3
      ? 'bg-emerald-500/20 text-emerald-400'
      : score >= 2
      ? 'bg-yellow-500/20 text-yellow-400'
      : 'bg-red-500/20 text-red-400';
  const Icon = score >= 3 ? CheckCircle : XCircle;
  return (
    <span className={`inline-flex items-center gap-1 text-xs font-bold px-2 py-0.5 rounded ${color}`}>
      <Icon className="w-3 h-3" />
      {score} / 4
    </span>
  );
}

function AgentTrace({ agent }: { agent: AgentInfo }) {
  const [open, setOpen] = useState(true);
  const openIssues = Object.entries(agent.open_issues || {});
  return (
    <div className="px-6 pb-4">
      <div className="bg-slate-800/60 rounded-xl border border-slate-700">
        <button
          onClick={() => setOpen((v) => !v)}
          className="w-full flex items-center gap-2 px-4 py-3 text-sm font-medium text-slate-200"
        >
          <Bot className="w-4 h-4 text-violet-400" />
          Agent run: {agent.steps} steps
          <span className={`ml-2 text-xs px-2 py-0.5 rounded ${agent.finished && openIssues.length === 0 ? 'bg-emerald-500/20 text-emerald-400' : 'bg-yellow-500/20 text-yellow-400'}`}>
            {agent.finished ? (openIssues.length === 0 ? 'All checks passed' : `Finished with ${openIssues.length} open issue(s)`) : 'Stopped at step limit'}
          </span>
          <span className="ml-auto text-xs text-slate-500">{open ? 'Hide' : 'Show'} trace</span>
        </button>
        {open && (
          <div className="px-4 pb-4 space-y-3">
            {agent.summary && <p className="text-sm text-slate-300">{agent.summary}</p>}
            {openIssues.length > 0 && (
              <ul className="text-xs text-yellow-300/80 list-disc pl-5">
                {openIssues.map(([art, probs]) => (
                  <li key={art}>{art.replace(/_/g, ' ')}: {probs.join(' | ')}</li>
                ))}
              </ul>
            )}
            <ol className="space-y-2 max-h-96 overflow-auto">
              {agent.trace.map((t) => (
                <li key={t.step} className="text-xs bg-slate-900 rounded-lg p-3 border border-slate-800">
                  <div className="flex flex-wrap items-center gap-2 mb-1">
                    <span className="text-slate-500">#{t.step}</span>
                    <span className="font-mono bg-violet-500/20 text-violet-300 px-2 py-0.5 rounded">{t.action}</span>
                    {typeof t.args.artifact === 'string' && <span className="text-slate-400">{t.args.artifact.replace(/_/g, ' ')}</span>}
                    {t.planner === 'fallback' && <span className="text-yellow-400">(fallback policy)</span>}
                  </div>
                  {t.thought && <p className="text-slate-400 italic">{t.thought}</p>}
                  {typeof t.args.instructions === 'string' && t.args.instructions && (
                    <p className="text-slate-400">Fix: {t.args.instructions}</p>
                  )}
                  <p className="text-slate-300 mt-1">{t.observation}</p>
                </li>
              ))}
            </ol>
          </div>
        )}
      </div>
    </div>
  );
}

function App() {
  const [description, setDescription] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [result, setResult] = useState<GenerateResponse | null>(null);
  const [activeTab, setActiveTab] = useState('er_diagram');
  const [error, setError] = useState<string | null>(null);
  const [selectedLLM, setSelectedLLM] = useState('gemini');
  const [selectedOutput, setSelectedOutput] = useState('all');
  const [sqlDialect, setSqlDialect] = useState('postgresql');
  const [agentMode, setAgentMode] = useState(false);
  const useAgent = agentMode && selectedOutput === 'all';
  const [regeneratingTab, setRegeneratingTab] = useState<string | null>(null);
  const [editedTabs, setEditedTabs] = useState<Record<string, boolean>>({});
  const [regenInstructions, setRegenInstructions] = useState<Record<string, string>>({});

  const describeError = (err: unknown): string => {
    if (err instanceof TypeError) {
      if (err.message.includes('Failed to fetch') || err.message.includes('NetworkError')) {
        return 'Unable to connect to server at http://127.0.0.1:8000. Please ensure the backend is running.';
      }
      return `Network error: ${err.message}`;
    }
    if (err instanceof Error) return err.message;
    return 'An unexpected error occurred';
  };

  const handleGenerate = async () => {
    if (!description.trim()) return;
    setIsLoading(true);
    setError(null);
    setResult(null);
    setEditedTabs({});
    try {
      const response = await fetch(useAgent ? AGENT_URL : API_URL, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(
          useAgent
            ? { description, llm: selectedLLM, sql_dialect: sqlDialect }
            : { description, llm: selectedLLM, output_type: selectedOutput, sql_dialect: sqlDialect },
        ),
        mode: 'cors',
      });
      if (!response.ok) {
        const errorText = await response.text().catch(() => '');
        throw new Error(`Server error (${response.status}): ${errorText || response.statusText}`);
      }
      const data = await response.json();
      if (data.error) throw new Error(data.error);
      setResult(data);
      setActiveTab(selectedOutput !== 'all' ? selectedOutput : 'er_diagram');
    } catch (err) {
      setError(describeError(err));
    } finally {
      setIsLoading(false);
    }
  };

  // Regenerate ONE tab and merge it into the existing result
  const handleRegenerate = async (tabId: string) => {
    if (!description.trim() || !result) return;
    setRegeneratingTab(tabId);
    setError(null);
    const instructions = (regenInstructions[tabId] || '').trim();
    try {
      const response = await fetch(API_URL, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          description,
          llm: selectedLLM,
          output_type: tabId,
          instructions,                                   // empty = regenerate from scratch
          current_output: instructions ? (result[tabId] || '') : '',
          use_backup: false,                              // never swap in dataset output here
          spec: result.spec,                              // keep names consistent with the other tabs
          sql_dialect: sqlDialect,
        }),
        mode: 'cors',
      });
      if (!response.ok) {
        const errorText = await response.text().catch(() => '');
        throw new Error(`Server error (${response.status}): ${errorText || response.statusText}`);
      }
      const data = await response.json();
      const newOutput = data[tabId];
      // Don't overwrite what the user already has with an error or empty value
      if (data.error || typeof newOutput !== 'string' || !newOutput.trim() || newOutput.startsWith('ERROR')) {
        throw new Error(data.error || (typeof newOutput === 'string' && newOutput) || 'Regeneration failed — the existing output was kept.');
      }
      setResult((prev) => ({
        ...(prev ?? {}),
        [tabId]: newOutput,
        validation: {
          ...(prev?.validation ?? {}),
          [tabId]: data.validation?.[tabId],
        },
      }));
      setEditedTabs((prev) => ({ ...prev, [tabId]: false }));
      setRegenInstructions((prev) => ({ ...prev, [tabId]: '' }));
    } catch (err) {
      setError(describeError(err));
    } finally {
      setRegeneratingTab(null);
    }
  };

  const handleEdit = (tabId: string, value: string) => {
    setResult((prev) => (prev ? { ...prev, [tabId]: value } : prev));
    setEditedTabs((prev) => ({ ...prev, [tabId]: true }));
  };

  const getValidation = (tabId: string): ValidationResult | undefined => {
    return result?.validation?.[tabId as keyof typeof result.validation];
  };

  const visibleTabs =
    selectedOutput === 'all'
      ? tabs
      : tabs.filter((t) => t.id === selectedOutput);

  const activeValidation = getValidation(activeTab);
  const isRegenerating = regeneratingTab !== null;

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">

      {/* Header */}
      <header className="border-b border-slate-800 bg-slate-900/50 backdrop-blur-sm sticky top-0 z-10">
        <div className="max-w-6xl mx-auto px-6 py-4 flex items-center gap-3">
          <div className="p-2 bg-emerald-500/20 rounded-lg">
            <Building2 className="w-6 h-6 text-emerald-400" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-white">ArchitectAI</h1>
            <p className="text-sm text-slate-400">Multi-LLM architecture diagram generator with validation</p>
          </div>
        </div>
      </header>

      {/* Main */}
      <main className="max-w-6xl mx-auto px-6 py-8">

        {/* Input Card */}
        <div className="bg-slate-900 rounded-2xl border border-slate-800 p-6 mb-8">
          <label className="block text-sm font-medium text-slate-300 mb-3">
            Business Description
          </label>
          <textarea
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Describe your business or system... e.g. A hospital system with doctors, patients, appointments and billing"
            className="w-full h-40 bg-slate-800 border border-slate-700 rounded-xl px-4 py-3 text-slate-100 placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-emerald-500/50 focus:border-emerald-500 resize-none transition-all"
            disabled={isLoading}
          />

          {/* Selectors Row */}
          <div className="mt-4 grid grid-cols-1 md:grid-cols-3 gap-4">
            <div>
              <label className="block text-sm font-medium text-slate-300 mb-2">Select LLM Model</label>
              <select
                value={selectedLLM}
                onChange={(e) => setSelectedLLM(e.target.value)}
                disabled={isLoading}
                className="w-full bg-slate-800 border border-slate-700 rounded-xl px-4 py-2 text-slate-100 focus:outline-none focus:ring-2 focus:ring-emerald-500/50"
              >
                {llmOptions.map((opt) => (
                  <option key={opt.value} value={opt.value}>{opt.label}</option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-sm font-medium text-slate-300 mb-2">Select Output Type</label>
              <select
                value={selectedOutput}
                onChange={(e) => setSelectedOutput(e.target.value)}
                disabled={isLoading}
                className="w-full bg-slate-800 border border-slate-700 rounded-xl px-4 py-2 text-slate-100 focus:outline-none focus:ring-2 focus:ring-emerald-500/50"
              >
                {outputOptions.map((opt) => (
                  <option key={opt.value} value={opt.value}>{opt.label}</option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-sm font-medium text-slate-300 mb-2">SQL Database</label>
              <select
                value={sqlDialect}
                onChange={(e) => setSqlDialect(e.target.value)}
                disabled={isLoading}
                className="w-full bg-slate-800 border border-slate-700 rounded-xl px-4 py-2 text-slate-100 focus:outline-none focus:ring-2 focus:ring-emerald-500/50"
              >
                {sqlDialectOptions.map((opt) => (
                  <option key={opt.value} value={opt.value}>{opt.label}</option>
                ))}
              </select>
            </div>
          </div>

          {/* Agent mode + Generate Button */}
          <div className="mt-4 flex flex-wrap items-center justify-between gap-4">
            <label className={`flex items-center gap-2 text-sm ${selectedOutput === 'all' ? 'text-slate-300' : 'text-slate-500'}`}>
              <input
                type="checkbox"
                checked={agentMode}
                onChange={(e) => setAgentMode(e.target.checked)}
                disabled={isLoading || selectedOutput !== 'all'}
                className="w-4 h-4 accent-violet-500"
              />
              <Bot className="w-4 h-4 text-violet-400" />
              Agent mode
              <span className="text-xs text-slate-500">
                {selectedOutput === 'all'
                  ? '(AI plans its own steps, checks diagrams/SQL and fixes problems)'
                  : '(only for All Outputs)'}
              </span>
            </label>
            <button
              onClick={handleGenerate}
              disabled={isLoading || !description.trim()}
              className="flex items-center gap-2 px-6 py-3 bg-emerald-500 hover:bg-emerald-400 disabled:bg-slate-700 disabled:text-slate-500 text-white font-medium rounded-xl transition-all duration-200 disabled:cursor-not-allowed shadow-lg shadow-emerald-500/20"
            >
              {isLoading ? (
                <><Loader2 className="w-5 h-5 animate-spin" />{useAgent ? 'Agent working...' : 'Generating...'}</>
              ) : (
                <>{useAgent ? <Bot className="w-5 h-5" /> : <Sparkles className="w-5 h-5" />}{useAgent ? 'Run Agent' : 'Generate'}</>
              )}
            </button>
          </div>
        </div>

        {/* Error */}
        {error && (
          <div className="bg-red-900/20 border border-red-800 rounded-xl p-6 mb-8">
            <div className="flex items-start gap-3">
              <AlertCircle className="w-5 h-5 text-red-400 flex-shrink-0 mt-0.5" />
              <div>
                <h3 className="font-medium text-red-400 mb-1">Error</h3>
                <p className="text-red-300/80 text-sm">{error}</p>
              </div>
            </div>
          </div>
        )}

        {/* Loading */}
        {isLoading && (
          <div className="flex flex-col items-center justify-center py-16">
            <div className="relative">
              <div className="w-16 h-16 border-4 border-slate-700 rounded-full" />
              <div className="absolute inset-0 w-16 h-16 border-4 border-emerald-500 rounded-full border-t-transparent animate-spin" />
            </div>
            <p className="mt-6 text-slate-400 text-lg">
              Generating {selectedOutput === 'all' ? 'all outputs' : selectedOutput.replace(/_/g, ' ')} with {llmDisplayName[selectedLLM]}...
            </p>
            <p className="text-slate-500 text-sm mt-2">
              {useAgent
                ? 'Agent mode can take a few minutes: it plans, generates, runs checks and fixes problems step by step'
                : 'This may take up to a minute (failed outputs are auto-fixed and retried)'}
            </p>
          </div>
        )}

        {/* Results */}
        {result && !isLoading && (
          <div className="bg-slate-900 rounded-2xl border border-slate-800 overflow-hidden">

            {/* Info Bar */}
            <div className="px-6 pt-4 pb-2 flex flex-wrap items-center gap-3">
              <span className="text-xs bg-emerald-500/20 text-emerald-400 px-3 py-1 rounded-full">
                Generated by: {llmDisplayName[result.llm_used || ''] || result.llm_used}
              </span>
              {result.domain_detected && result.domain_detected !== 'generic' && (
                <span className="text-xs bg-blue-500/20 text-blue-400 px-3 py-1 rounded-full capitalize">
                  Domain: {result.domain_detected.replace(/_/g, ' ')}
                </span>
              )}
              {result.source === 'dataset_backup' && (
                <span className="text-xs bg-yellow-500/20 text-yellow-400 px-3 py-1 rounded-full">
                  ⚠ From Dataset (live API call failed)
                </span>
              )}
              {(result.source === 'dataset_backup' || result.source === 'partial_backup') && (result.api_errors?.length ?? 0) > 0 && (
                <span className="text-xs text-yellow-300/80 basis-full">
                  Reason: {result.api_errors!.join(' · ')}
                </span>
              )}
              {result.source === 'partial_backup' && (
                <span className="text-xs bg-yellow-500/20 text-yellow-400 px-3 py-1 rounded-full">
                  ⚠ Some outputs from Dataset: {(result.fallback_tabs || []).map((t) => t.replace(/_/g, ' ')).join(', ')}
                </span>
              )}
            </div>

            {result.agent && <AgentTrace agent={result.agent} />}

            {/* Tabs */}
            <div className="border-b border-slate-800 overflow-x-auto mt-2">
              <div className="flex min-w-max">
                {visibleTabs.map((tab) => {
                  const Icon = tab.icon;
                  const validation = getValidation(tab.id);
                  return (
                    <button
                      key={tab.id}
                      onClick={() => setActiveTab(tab.id)}
                      className={`flex items-center gap-2 px-4 py-3 text-sm font-medium border-b-2 transition-all whitespace-nowrap ${
                        activeTab === tab.id
                          ? 'border-emerald-500 text-emerald-400 bg-emerald-500/10'
                          : 'border-transparent text-slate-400 hover:text-slate-200 hover:bg-slate-800/50'
                      }`}
                    >
                      <Icon className="w-4 h-4" />
                      {tab.label}
                      {validation && (
                        <span className={`text-xs font-bold ml-1 ${validation.score >= 3 ? 'text-emerald-400' : validation.score >= 2 ? 'text-yellow-400' : 'text-red-400'}`}>
                          {validation.score}/4
                        </span>
                      )}
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Tab Content */}
            <div className="p-6">
              {/* Editable output */}
              <textarea
                value={String(result[activeTab] ?? '')}
                onChange={(e) => handleEdit(activeTab, e.target.value)}
                placeholder="No content available for this output"
                className="w-full bg-slate-950 rounded-xl p-4 overflow-auto h-[400px] text-sm text-slate-300 font-mono focus:outline-none focus:ring-1 focus:ring-emerald-500/50 resize-none"
                spellCheck={false}
              />
              {editedTabs[activeTab] && (
                <p className="mt-2 text-xs text-slate-500">
                  ✎ Edited by you — the validation score below is from the original generated output.
                </p>
              )}

              {/* Validation Box */}
              {activeValidation && (
                <div className="mt-4 p-4 bg-slate-800 rounded-xl border border-slate-700">
                  <div className="flex items-center gap-3 mb-2">
                    <span className="text-sm font-medium text-slate-300">Validation Score:</span>
                    <ScoreBadge score={activeValidation.score} />
                    <span className="text-xs text-slate-500 ml-auto">
                      {activeValidation.score === 4
                        ? '✅ Excellent'
                        : activeValidation.score === 3
                        ? '✅ Good'
                        : activeValidation.score === 2
                        ? '⚠ Needs improvement'
                        : '❌ Incomplete'}
                    </span>
                  </div>
                  <p className="text-xs text-slate-400">{activeValidation.feedback}</p>

                  {/* Missing items chips */}
                  {(activeValidation.missing?.length ?? 0) > 0 && (
                    <div className="mt-2 flex flex-wrap gap-1">
                      {activeValidation.missing!.map((item) => (
                        <span key={item} className="text-xs bg-red-500/10 text-red-400 border border-red-500/20 px-2 py-0.5 rounded">
                          Missing: {item}
                        </span>
                      ))}
                    </div>
                  )}
                  {(activeValidation.missing_actors?.length ?? 0) > 0 && (
                    <div className="mt-2 flex flex-wrap gap-1">
                      {activeValidation.missing_actors!.map((item) => (
                        <span key={item} className="text-xs bg-orange-500/10 text-orange-400 border border-orange-500/20 px-2 py-0.5 rounded">
                          Missing actor: {item}
                        </span>
                      ))}
                    </div>
                  )}
                  {(activeValidation.missing_cases?.length ?? 0) > 0 && (
                    <div className="mt-2 flex flex-wrap gap-1">
                      {activeValidation.missing_cases!.map((item) => (
                        <span key={item} className="text-xs bg-yellow-500/10 text-yellow-400 border border-yellow-500/20 px-2 py-0.5 rounded">
                          Missing case: {item}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              )}

              {/* Regenerate / refine with optional instructions */}
              <div className="mt-4 p-4 bg-slate-800/60 rounded-xl border border-slate-700">
                <label className="block text-sm font-medium text-slate-300 mb-2">
                  Regenerate with instructions <span className="text-slate-500 font-normal">(optional)</span>
                </label>
                <textarea
                  value={regenInstructions[activeTab] || ''}
                  onChange={(e) => setRegenInstructions((prev) => ({ ...prev, [activeTab]: e.target.value }))}
                  placeholder="e.g. Add a Nurse entity, rename Client to Customer, include payment status"
                  className="w-full h-20 bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-sm text-slate-200 placeholder-slate-500 focus:outline-none focus:ring-1 focus:ring-emerald-500/50 resize-none"
                  disabled={isRegenerating}
                />
                <p className="mt-1 text-xs text-slate-500">
                  With instructions, the AI revises the text above (including your edits). Empty = regenerate from scratch.
                </p>
                <button
                  onClick={() => handleRegenerate(activeTab)}
                  disabled={isRegenerating}
                  className="mt-3 flex items-center gap-2 px-4 py-2 bg-emerald-500/20 hover:bg-emerald-500/30 disabled:opacity-50 disabled:cursor-not-allowed text-emerald-400 text-sm rounded-lg transition-all"
                >
                  {regeneratingTab === activeTab ? (
                    <Loader2 className="w-4 h-4 animate-spin" />
                  ) : (
                    <Sparkles className="w-4 h-4" />
                  )}
                  {regeneratingTab === activeTab
                    ? 'Regenerating...'
                    : (regenInstructions[activeTab] || '').trim()
                    ? 'Apply instructions & regenerate'
                    : 'Regenerate from scratch'}
                </button>
              </div>

              {/* Rendered PlantUML preview for diagram tabs */}
              {DIAGRAM_TABS.includes(activeTab) && (
                <PlantUMLPreview code={String(result[activeTab] ?? '')} />
              )}
            </div>
          </div>
        )}

        {/* Empty State */}
        {!result && !isLoading && !error && (
          <div className="flex flex-col items-center justify-center py-16 text-center">
            <div className="p-4 bg-slate-800 rounded-2xl mb-4">
              <Building2 className="w-12 h-12 text-slate-600" />
            </div>
            <h3 className="text-lg font-medium text-slate-400 mb-2">No architecture generated yet</h3>
            <p className="text-slate-500 max-w-md">
              Select an LLM, choose output type, enter a business description and click Generate
            </p>
          </div>
        )}

      </main>
    </div>
  );
}

export default App;
