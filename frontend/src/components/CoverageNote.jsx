// Keep in step with RISK_DATABASE in backend/risk/risk_levels.py.
const CHECKED_TYPES = [
    "Camera",
    "Microphone",
    "Location",
    "Contacts",
    "Photos",
    "Cookies",
    "Usage analytics",
    "Device information",
    "Payment information",
    "Third-party sharing",
];

function CoverageNote() {
    return (
        <div
            className="
                rounded-2xl
                border border-white/10
                bg-white/5
                p-4
                text-sm
                text-slate-400
            "
        >
            <p className="font-medium text-slate-200">
                SentinelAI can miss things. No finding doesn&apos;t mean no risk.
            </p>
            <p className="mt-1">
                It checks {CHECKED_TYPES.length} types: {CHECKED_TYPES.join(", ")}.
            </p>
        </div>
    );
}

export default CoverageNote;
