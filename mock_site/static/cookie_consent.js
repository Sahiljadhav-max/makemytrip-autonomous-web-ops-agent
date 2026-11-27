
(function () {
    "use strict";

    const STORAGE_KEY = "skynest_cookie_consent";

    function initializeCookieConsent() {
        if (sessionStorage.getItem(STORAGE_KEY)) {
            return;
        }

        const overlay = document.createElement("div");
        overlay.id = "cookie-consent-overlay";

        overlay.innerHTML = `
            <div class="cookie-consent-dialog"
                 role="dialog"
                 aria-modal="true"
                 aria-label="Cookie preferences">
                <h2>Cookie Preferences</h2>
                <p>
                    SkyNest Holidays uses cookies to improve
                    your browsing experience.
                </p>
                <div class="cookie-actions">
                    <button id="accept-cookies" type="button">
                        Accept Cookies
                    </button>
                    <button id="reject-cookies" type="button">
                        Reject Cookies
                    </button>
                </div>
            </div>
        `;

        document.body.appendChild(overlay);

        function savePreference(value) {
            sessionStorage.setItem(STORAGE_KEY, value);
            overlay.remove();
        }

        document
            .getElementById("accept-cookies")
            .addEventListener("click", function () {
                savePreference("accepted");
            });

        document
            .getElementById("reject-cookies")
            .addEventListener("click", function () {
                savePreference("rejected");
            });
    }

    if (document.readyState === "loading") {
        document.addEventListener(
            "DOMContentLoaded",
            initializeCookieConsent
        );
    } else {
        initializeCookieConsent();
    }
})();
