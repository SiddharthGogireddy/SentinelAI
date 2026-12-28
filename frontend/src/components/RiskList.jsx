import { Shield } from "lucide-react";
import { explainRisk } from "../services/api";
import { useState } from "react";

// The clause, with its most relevant sentence marked.
function Evidence({ text, highlight }) {
    const start = highlight ? text.indexOf(highlight) : -1;

    if (start < 0) return text;

    const end = start + highlight.length;

    return (
        <>
            {text.slice(0, start)}
            <mark className="rounded bg-emerald-400/25 px-0.5 text-white">
                {text.slice(start, end)}
            </mark>
            {text.slice(end)}
        </>
    );
}

function RiskList({ results, uploadedPDF, onDownload }) {
    const [explanations, setExplanations] = useState({});
    const [loadingExplanation, setLoadingExplanation] = useState({});
    const [explanationErrors, setExplanationErrors] = useState({});
    async function handleExplain(clause, labels, key) {

    setExplanationErrors(prev => ({
        ...prev,
        [key]: null,
    }));

    setLoadingExplanation(prev => ({
        ...prev,
        [key]: true,
    }));

    try {

        const response = await explainRisk(
            clause,
            labels
        );

        setExplanations(prev => ({
            ...prev,
            [key]: response.explanation,
        }));

    } catch (error) {

        console.error(error);

        // The previous explanation, if any, stays on screen.
        setExplanationErrors(prev => ({
            ...prev,
            [key]: error.response?.data?.detail
                || "Couldn't reach the SentinelAI backend.",
        }));

    } finally {

        setLoadingExplanation(prev => ({
            ...prev,
            [key]: false,
        }));

    }
}
    if (!results.length) {
        return (
            <div className="
                rounded-2xl
                border border-white/10
                bg-white/5
                p-10
                text-center
                text-slate-400
                backdrop-blur-xl
            ">
                No analysis yet.
                <br />
                Paste a privacy policy and click Analyze.
            </div>
        );
    }

    
   return (
    <div className="space-y-4">

        {uploadedPDF && (
            <div className="flex justify-center">
                <button
                    onClick={onDownload}
                    className="
                        rounded-xl
                        bg-red-500
                        px-6
                        py-3
                        font-semibold
                        text-white
                        hover:bg-red-400
                        transition
                    "
                >
                    Download Highlighted PDF
                </button>
            </div>
        )}

        {results.flatMap((result, resultIndex) =>
            result.alerts.map((alert, alertIndex) => {

                // Includes the clause so that a new analysis never shows
                // an explanation left over from the previous one.
                const key = `${resultIndex}-${alertIndex}-${result.clause}`;

                return (

                <div
                    key={key}
                    className="
                        rounded-2xl
                        border border-white/10
                        bg-white/5
                        p-5
                        backdrop-blur-xl
                        transition-all
                        duration-300
                        hover:border-emerald-400/30
                        hover:-translate-y-1
                    "
                >
                    <div className="space-y-4">

                        <div className="flex items-start justify-between">

                            <div className="flex items-start gap-4">

                                <Shield
                                    className="mt-1 text-emerald-400"
                                    size={22}
                                />

                                <div>
                                    <h2 className="text-lg font-semibold">
                                        {alert.title}
                                    </h2>

                                    <p className="text-sm text-slate-400">
                                        {alert.message}
                                    </p>

                                    <p className="mt-2 flex items-center gap-2 text-xs text-slate-400">
                                        <span
                                            className={`rounded-full px-2 py-0.5 font-semibold ${
                                                alert.detected_by === "model"
                                                    ? "bg-cyan-500/20 text-cyan-300"
                                                    : "bg-slate-500/20 text-slate-300"
                                            }`}
                                        >
                                            {alert.detected_by === "model" ? "Model" : "Rule"}
                                        </span>
                                        {alert.detected_by === "model"
                                            ? `Model score ${alert.score.toFixed(2)}`
                                            : `Matched keyword "${alert.keyword}"`}
                                    </p>
                                </div>

                            </div>
                            
                            <span
                                className={`rounded-full px-4 py-1 text-sm font-semibold ${
                                    alert.note
                                        ? "bg-violet-500/20 text-violet-300"
                                        : alert.level === "High"
                                        ? "bg-red-500/20 text-red-300"
                                        : alert.level === "Medium"
                                        ? "bg-yellow-500/20 text-yellow-300"
                                        : "bg-emerald-500/20 text-emerald-300"
                                }`}
                            >
                                {/* The clause also says data is not shared,
                                    so "High" alone could be misleading. */}
                                {alert.note ? "Needs review" : alert.level}
                            </span>

                        </div>

                        {alert.evidence && (
                            <div className="rounded-xl border border-white/5 bg-black/20 p-3">
                                <p className="mb-2 text-xs uppercase tracking-wider text-slate-500">
                                    Evidence
                                </p>

                                <p className="whitespace-pre-line text-sm italic text-slate-300">
                                    &quot;<Evidence
                                        text={alert.evidence}
                                        highlight={alert.highlight}
                                    />&quot;
                                </p>

                                {alert.note && (
                                    <p className="mt-3 text-sm text-yellow-200">
                                        {alert.note}
                                    </p>
                                )}
                            </div>
                        )}
                        {result.page && (
    <div className="
        rounded-xl
        border border-purple-500/20
        bg-purple-500/5
        p-3
    ">
        <p className="
            text-xs
            uppercase
            tracking-wider
            text-purple-300
        ">
            Found On
        </p>

        <p className="text-sm text-slate-300">
            Page {result.page}
        </p>
    </div>
)}
                        {result.source && (
    <div className="text-xs text-slate-500">
        Source: {result.source}
    </div>
)}

                       
                            <div className="flex flex-col items-start">
   <button
    disabled={loadingExplanation[key]}
    onClick={() =>
        handleExplain(
            result.clause,
            result.labels,
            key
        )
    }
    className="
        rounded-xl
        border border-cyan-500/30
        bg-cyan-500/10
        px-4
        py-2
        text-sm
        font-medium
        text-cyan-300
        transition-all
        hover:bg-cyan-500/20
        disabled:opacity-50
    "
>
    {loadingExplanation[key]
        ? "Generating..."
        : explanations[key]
        ? "Regenerate Explanation"
        : "Explain with AI"}
</button>
{explanationErrors[key] && (
    <p role="alert" className="mt-3 text-sm text-red-300">
        {explanationErrors[key]}
    </p>
)}
{explanations[key] && (
    <div className="
        mt-4
        rounded-xl
        border border-cyan-500/20
        bg-cyan-500/5
        p-4
    ">
        <p className="mb-2 text-xs uppercase tracking-wider text-cyan-300">
            AI Explanation
        </p>

        <p className="text-sm leading-relaxed text-slate-300">
            {explanations[key]}
        </p>
    </div>
)}
</div>

                    </div>
                </div>

                );
            })
        )}

    </div>
);
}

export default RiskList;