const API = "http://127.0.0.1:8000/api/analyze";

const status = document.getElementById("results");

async function analyzeCurrentPage() {
    status.textContent = "Analyzing...";

    const [tab] = await chrome.tabs.query({
        active: true,
        currentWindow: true
    });

    const target = { tabId: tab.id };

    const [{ result: text }] = await chrome.scripting.executeScript({
        target,
        files: ["content.js"]
    });

    // Sent from the popup because browsers block web pages from
    // calling a server on this computer.
    const response = await fetch(API, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text })
    });

    if (!response.ok) {
        throw new Error(`The backend answered with ${response.status}`);
    }

    await chrome.scripting.executeScript({
        target,
        func: data => console.log("SentinelAI:", data),
        args: [await response.json()]
    });

    status.textContent = "Done. Open the page's console (F12) to see the results.";
}

document
    .getElementById("analyzeBtn")
    .addEventListener("click", () => {
        analyzeCurrentPage().catch(error => {
            console.error(error);
            status.textContent =
                "Analysis failed. Check that the SentinelAI backend is running.";
        });
    });
