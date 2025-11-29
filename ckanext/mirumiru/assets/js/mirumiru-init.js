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
                    console.log("Server does not support byte ranges.");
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

                console.log(`Fetched bytes ${rangeStart}-${rangeEnd}`);

                buffer += chunk;
                fetched += chunk.length;

                console.log("Total bytes fetched:", fetched);
            }

            await this.highlight(buffer);
        },

        async highlight(content) {
            const language = await this.mapExtToLanguage(this.options.language);

            // Escape HTML to safely display text
            const escaped = content.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

            // Wrap in <pre><code> with Prism classes
            this.el[0].innerHTML = `<pre><code class="language-${language}">${escaped}</code></pre>`;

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
                default:
                    return formatLower;
            }
        },
    };
});
