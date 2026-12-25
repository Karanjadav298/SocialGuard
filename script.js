
const profileForm = document.querySelector("#profile-form");
const formError = document.querySelector("#form-error");
const resultsPanel = document.querySelector("#results-panel");
const resultProfile = document.querySelector("#result-profile");
const riskScore = document.querySelector("#risk-score");
const riskLevel = document.querySelector("#risk-level");
const riskBadge = document.querySelector("#risk-badge");
const scoreTrack = document.querySelector("#score-track");
const scoreFill = document.querySelector("#score-fill");
const assessmentNote = document.querySelector("#assessment-note");
const comparisonScope = document.querySelector("#comparison-scope");
const indicatorList = document.querySelector("#indicator-list");
const emptyIndicators = document.querySelector("#empty-indicators");
const recommendationList = document.querySelector("#recommendation-list");
const analyzeButton = document.querySelector("#analyze-button");
const analyzeButtonLabel = document.querySelector("#analyze-button-label");
const analysisStatus = document.querySelector("#analysis-status");
const menuToggle = document.querySelector(".menu-toggle");
const primaryNavigation = document.querySelector("#primary-navigation");
const backendStatus = document.querySelector("#backend-status");
const backendStatusLabel = document.querySelector("#backend-status-label");
const backendStatusDetail = document.querySelector("#backend-status-detail");
const API_BASE_URL = "https://socialguard-kras.onrender.com";
const USERNAME_PATTERN = /^[A-Za-z0-9._]{1,30}$/;

async function apiRequest(path, options = {}) {
    let response;

    try {
        response = await fetch(`${API_BASE_URL}${path}`, {
            ...options,
            headers: {
                Accept: "application/json",
                ...options.headers,
            },
        });
    } catch {
        throw new Error("Could not reach the API. Check that the backend is running and that CORS allows this frontend.");
    }

    let payload;
    try {
        payload = await response.json();
    } catch {
        throw new Error(`The API returned an invalid response (HTTP ${response.status}).`);
    }

    if (!response.ok || payload?.success !== true) {
        const details = Array.isArray(payload?.error?.details)
            ? payload.error.details.map((item) => item.message).filter(Boolean).join(" ")
            : "";
        const message = payload?.error?.message || `The API request failed (HTTP ${response.status}).`;
        throw new Error([message, details].filter(Boolean).join(" "));
    }

    return payload.data;
}

async function checkBackendConnection() {
    backendStatus.dataset.state = "checking";
    backendStatusLabel.textContent = "Checking connection";
    backendStatusDetail.textContent = "Contacting the SocialGuard API...";

    try {
        const health = await apiRequest("/api/health");
        if (health?.status !== "ok") {
            throw new Error("The API responded, but its health check did not pass.");
        }

        backendStatus.dataset.state = "connected";
        backendStatusLabel.textContent = "Connected";
        backendStatusDetail.textContent = "SocialGuard API is responding.";
    } catch (error) {
        backendStatus.dataset.state = "disconnected";
        backendStatusLabel.textContent = "Disconnected";
        backendStatusDetail.textContent = error.message;
    }
}

function setFormError(message) {
    formError.textContent = message;
    formError.hidden = !message;
}

function readUsername(selector, required) {
    const enteredValue = document.querySelector(selector).value.trim();
    const username = enteredValue.startsWith("@") ? enteredValue.slice(1) : enteredValue;

    if (!username) {
        if (required) {
            throw new Error("Enter the suspected Instagram username.");
        }
        return null;
    }

    if (!USERNAME_PATTERN.test(username)) {
        throw new Error("Instagram usernames must be 1 to 30 characters and use only letters, numbers, periods, or underscores.");
    }

    return username;
}

function readOptionalText(selector, maximumLength, label) {
    const value = document.querySelector(selector).value.trim();
    if (value.length > maximumLength) {
        throw new Error(`${label} must be ${maximumLength} characters or fewer.`);
    }
    return value || null;
}

function getAnalysisRequest() {
    return {
        suspected_username: readUsername("#suspected-username", true),
        original_username: readUsername("#original-username", false),
        suspected_display_name: readOptionalText("#suspected-display-name", 30, "Display name"),
        original_display_name: readOptionalText("#original-display-name", 30, "Original display name"),
        suspected_bio: readOptionalText("#suspected-bio", 150, "Bio"),
        original_bio: readOptionalText("#original-bio", 150, "Original bio"),
    };
}

function appendListItem(list, text, className = "") {
    const item = document.createElement("li");
    if (className) {
        item.className = className;
    }
    item.textContent = text;
    list.append(item);
}

function renderAnalysis(result) {
    const score = Number(result.risk_score);
    const indicators = Array.isArray(result.indicators) ? result.indicators : [];
    const recommendations = Array.isArray(result.recommendations) ? result.recommendations : [];
    const contributionTotal = indicators.reduce((total, indicator) => total + Number(indicator.points || 0), 0);

    if (!Number.isInteger(score) || score < 0 || score > 100 || contributionTotal !== score) {
        throw new Error("The API returned an invalid score breakdown. Please try again.");
    }

    const normalizedRisk = String(result.risk_level || "").toLowerCase();
    if (!["low", "medium", "high"].includes(normalizedRisk)) {
        throw new Error("The API returned an unknown risk category. Please try again.");
    }

    resultProfile.textContent = `@${result.suspected_username}`;
    riskScore.textContent = String(score);
    riskLevel.textContent = result.risk_level;
    riskBadge.dataset.risk = normalizedRisk;
    scoreFill.style.width = `${score}%`;
    scoreTrack.setAttribute("aria-valuenow", String(score));
    scoreTrack.setAttribute("aria-valuetext", `${score} out of 100`);
    assessmentNote.textContent = result.assessment_note;

    const fieldLabels = {
        username: "usernames",
        display_name: "display names",
        bio: "bios",
    };
    const comparedFields = Array.isArray(result.comparison_fields)
        ? result.comparison_fields.map((field) => fieldLabels[field]).filter(Boolean)
        : [];
    comparisonScope.textContent = comparedFields.length
        ? `Compared fields: ${comparedFields.join(", ")}.`
        : "No original-account comparison fields were supplied.";

    indicatorList.replaceChildren();
    indicators.forEach((indicator) => {
        const item = document.createElement("li");
        item.className = "indicator-item";

        const heading = document.createElement("div");
        heading.className = "indicator-heading";
        const label = document.createElement("span");
        label.textContent = indicator.label;
        const points = document.createElement("span");
        points.className = "indicator-points";
        points.textContent = `+${indicator.points} points`;
        heading.append(label, points);

        const reason = document.createElement("p");
        reason.textContent = indicator.reason;
        item.append(heading, reason);
        indicatorList.append(item);
    });
    emptyIndicators.hidden = indicators.length > 0;

    recommendationList.replaceChildren();
    recommendations.forEach((recommendation) => appendListItem(recommendationList, recommendation));
}

profileForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    resultsPanel.hidden = true;
    setFormError("");
    analysisStatus.hidden = true;
    analysisStatus.textContent = "";

    let requestBody;
    try {
        requestBody = getAnalysisRequest();
    } catch (error) {
        setFormError(error.message);
        document.querySelector("#suspected-username").focus();
        return;
    }

    analyzeButton.disabled = true;
    analyzeButtonLabel.textContent = "Analyzing...";
    analysisStatus.hidden = false;
    analysisStatus.textContent = "Comparing the information you entered...";

    try {
        const result = await apiRequest("/api/profile/analyze", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(requestBody),
        });
        renderAnalysis(result);
        resultsPanel.hidden = false;
        analysisStatus.textContent = "Assessment complete.";
        resultsPanel.scrollIntoView({ behavior: "smooth", block: "nearest" });
    } catch (error) {
        setFormError(error.message);
        analysisStatus.textContent = "Assessment could not be completed.";
    } finally {
        analyzeButton.disabled = false;
        analyzeButtonLabel.textContent = "Analyze Profile";
    }
});

menuToggle.addEventListener("click", () => {
    const isExpanded = menuToggle.getAttribute("aria-expanded") === "true";
    menuToggle.setAttribute("aria-expanded", String(!isExpanded));
    menuToggle.setAttribute("aria-label", isExpanded ? "Open navigation" : "Close navigation");
    primaryNavigation.classList.toggle("is-open", !isExpanded);
});

primaryNavigation.querySelectorAll("a").forEach((link) => {
    link.addEventListener("click", () => {
        menuToggle.setAttribute("aria-expanded", "false");
        menuToggle.setAttribute("aria-label", "Open navigation");
        primaryNavigation.classList.remove("is-open");
    });
});

checkBackendConnection();

const pictureForm = document.querySelector("#picture-comparison-form");
const pictureError = document.querySelector("#picture-form-error");
const pictureStatus = document.querySelector("#picture-status");
const pictureCompareButton = document.querySelector("#picture-compare-button");
const pictureCompareLabel = document.querySelector("#picture-compare-label");
const pictureResults = document.querySelector("#picture-results");
const pictureObjectUrls = new Map();

const MAX_PICTURE_SIZE = 10 * 1024 * 1024;
const ALLOWED_PICTURE_TYPES = new Set(["image/jpeg", "image/png", "image/webp"]);

function setPictureError(message) {
    pictureError.textContent = message;
    pictureError.hidden = !message;
}

function setPicturePreview(input, preview) {
    const previousUrl = pictureObjectUrls.get(input.id);
    if (previousUrl) {
        URL.revokeObjectURL(previousUrl);
        pictureObjectUrls.delete(input.id);
    }

    preview.replaceChildren();
    const file = input.files?.[0];
    if (!file) {
        const placeholder = document.createElement("span");
        placeholder.textContent = input.id === "original-picture"
            ? "Choose an original picture"
            : "Choose a suspected picture";
        preview.append(placeholder);
        return;
    }

    const url = URL.createObjectURL(file);
    pictureObjectUrls.set(input.id, url);
    const image = document.createElement("img");
    image.src = url;
    image.alt = input.id === "original-picture"
        ? "Original account profile picture preview"
        : "Suspected account profile picture preview";
    preview.append(image);
}

["original-picture", "suspected-picture"].forEach((id) => {
    const input = document.querySelector(`#${id}`);
    const preview = document.querySelector(`#${id}-preview`);
    input.addEventListener("change", () => {
        setPictureError("");
        pictureResults.hidden = true;
        setPicturePreview(input, preview);
    });
});

function validatePictureFile(input) {
    const file = input.files?.[0];
    if (!file) {
        return Promise.reject(new Error(
            input.id === "original-picture"
                ? "Choose an original account profile picture."
                : "Choose a suspected account profile picture."
        ));
    }
    if (!ALLOWED_PICTURE_TYPES.has(file.type)) {
        return Promise.reject(new Error("Use a JPEG, PNG, or WebP image."));
    }
    if (file.size > MAX_PICTURE_SIZE) {
        return Promise.reject(new Error("Each profile picture must be 10 MB or smaller."));
    }

    return new Promise((resolve, reject) => {
        const url = URL.createObjectURL(file);
        const image = new Image();
        image.onload = () => {
            URL.revokeObjectURL(url);
            if (image.naturalWidth > 4096 || image.naturalHeight > 4096) {
                reject(new Error("Each profile picture must be 4096 × 4096 pixels or smaller."));
                return;
            }
            if (image.naturalWidth * image.naturalHeight > 25_000_000) {
                reject(new Error("Each profile picture must be 25 megapixels or smaller."));
                return;
            }
            resolve(file);
        };
        image.onerror = () => {
            URL.revokeObjectURL(url);
            reject(new Error("The selected file is not a readable image."));
        };
        image.src = url;
    });
}

pictureForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    setPictureError("");
    pictureResults.hidden = true;

    try {
        await Promise.all([
            validatePictureFile(document.querySelector("#original-picture")),
            validatePictureFile(document.querySelector("#suspected-picture")),
        ]);
    } catch (error) {
        setPictureError(error.message);
        return;
    }

    const formData = new FormData(pictureForm);
    pictureCompareButton.disabled = true;
    pictureCompareLabel.textContent = "Comparing...";
    pictureStatus.hidden = false;
    pictureStatus.textContent = "Processing the two uploaded pictures...";

    try {
        const response = await fetch(`${API_BASE_URL}/api/profile-picture/compare`, {
            method: "POST",
            body: formData,
        });
        const payload = await response.json();
        if (!response.ok || payload?.success !== true) {
            const details = Array.isArray(payload?.error?.details)
                ? payload.error.details.map((item) => item.message).filter(Boolean).join(" ")
                : payload?.detail;
            throw new Error(payload?.error?.message || details || "The pictures could not be compared.");
        }

        const result = payload.data;
        document.querySelector("#picture-classification").textContent = result.classification;
        document.querySelector("#picture-category").textContent = result.category.replaceAll("_", " ");
        document.querySelector("#picture-score").textContent = String(result.similarity_score);
        document.querySelector("#picture-score-fill").style.width = `${result.similarity_score}%`;
        document.querySelector("#picture-explanation").textContent = result.explanation;
        document.querySelector("#picture-distance").textContent =
            `Perceptual hash Hamming distance: ${result.hamming_distance} out of ${result.hash_size} bits. ` +
            `Similarity is calculated as (64 - distance) ÷ 64 × 100, rounded to a whole number; exact matches are reported as 100%.`;
        document.querySelector("#picture-caveat").textContent = result.identity_caveat;
        pictureResults.hidden = false;
        pictureStatus.textContent = "Comparison complete.";
        pictureResults.scrollIntoView({ behavior: "smooth", block: "nearest" });
    } catch (error) {
        setPictureError(error.message);
        pictureStatus.textContent = "Comparison could not be completed.";
    } finally {
        pictureCompareButton.disabled = false;
        pictureCompareLabel.textContent = "Compare pictures";
    }
});

window.addEventListener("beforeunload", () => {
    pictureObjectUrls.forEach((url) => URL.revokeObjectURL(url));
});
