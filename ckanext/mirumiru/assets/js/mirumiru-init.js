ckan.module("mirumiru-init", function () {
    "use strict";

    return {
        options: {
            fileUrl: null,
            language: "json",
            maxSize: 1 * 1024 * 1024, // 1 MB
            chunkSize: 128 * 1024, // 128 KB
        },

        async initialize() {
            if (!this.options.fileUrl) {
                console.error("mirumiru-init: fileUrl option is required");
                return;
            }

            try {
                await this.fetchAndRender();
            } catch (error) {
                this.el[0].innerText = `Error loading file: ${error.message}`;
            }
        },

        async fetchAndRender() {
            const url = this.options.fileUrl;
            const chunkSize = this.options.chunkSize;
            const maxBytes = this.options.maxSize;

            let fetched = 0;
            let buffer = "";

            while (fetched < maxBytes) {
                const rangeStart = fetched;
                const rangeEnd = rangeStart + chunkSize - 1;
                const urlWithParams = new URL(url, window.location.origin);

                urlWithParams.searchParams.set('chunk_size', chunkSize);

                const response = await fetch(urlWithParams.toString(), {
                    headers: { Range: `bytes=${rangeStart}-${rangeEnd}` },
                });

                // If server doesn't support ranges, it returns 200 with full content
                if (response.status === 200) {
                    // Server sent entire file, read it all
                    buffer = await response.text();
                    // Truncate if exceeds maxSize
                    if (buffer.length > maxBytes) {
                        buffer = buffer.substring(0, maxBytes);
                    }
                    break;
                }

                // Stop on error except 206 (partial content)
                if (!response.ok && response.status !== 206) {
                    console.error(`Error fetching bytes ${rangeStart}-${rangeEnd}: ${response.status} ${response.statusText}`);
                    break;
                }

                const chunk = await response.text();

                if (!chunk || chunk.length === 0) {
                    break; // EOF
                }

                buffer += chunk;
                fetched += chunk.length;

                // A partial response shorter than what we asked for means the
                // server has nothing left to give - stop instead of requesting
                // the next range, which would land past EOF and 416.
                if (chunk.length < chunkSize) {
                    break;
                }
            }

            await this.highlight(buffer);
        },

        async highlight(content) {
            const rawLanguage = await this.mapExtToLanguage(this.options.language);

            // Escape HTML to safely display text and the language token alike -
            // both end up inside an innerHTML template string, and the language
            // is attacker-controllable (it comes from the resource's format field).
            const escapeHtml = (value) => String(value)
                .replace(/&/g, "&amp;")
                .replace(/</g, "&lt;")
                .replace(/>/g, "&gt;")
                .replace(/"/g, "&quot;")
                .replace(/'/g, "&#39;");

            const language = escapeHtml(rawLanguage);
            const escaped = escapeHtml(content);

            // Wrap in <pre><code> with Prism classes
            this.el[0].innerHTML = `<pre><code class="language-${language}">${escaped}</code></pre>`;

            // Plain text has no Prism grammar to load - avoid a pointless
            // autoloader fetch of a language file that doesn't exist.
            if (rawLanguage === "none") {
                return;
            }

            // Highlight with Prism
            Prism.plugins.autoloader.languages_path = '/prism/languages/';
            Prism.highlightElement(this.el[0].querySelector("code"), true);
        },

        async mapExtToLanguage(format) {
            const formatLower = format.toLowerCase();
            switch (formatLower) {
                case "md":
                    return "markdown";
                case "yml":
                    return "yaml";
                case "htm":
                    return "html";
                case "js":
                    return "javascript";
                case "ts":
                    return "typescript";
                case "py":
                    return "python";
                case "rb":
                    return "ruby";
                case "rs":
                    return "rust";
                case "jsonld":
                    return "json";
                case "rst":
                    return "rest";
                case "dockerfile":
                    return "docker";
                case "sh":
                    return "bash";
                case "h":
                    return "c";
                case "hpp":
                case "cc":
                    return "cpp";
                case "gql":
                    return "graphql";
                case "xhtml":
                    return "html";
                case "rdf":
                    return "xml";
                case "ttl":
                    return "turtle";
                case "txt":
                    return "none";
                default:
                    return formatLower;
            }
        },
    };
});
