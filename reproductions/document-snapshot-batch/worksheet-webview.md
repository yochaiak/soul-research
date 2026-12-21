# Worksheet receipt credits in a packaged Desktop WebView

A hidden, ad-hoc signed macOS QA app exercised the native worksheet commands through actual Tauri IPC in WKWebView. Strict deep signature verification passed. The dedicated QA frontend imports the Desktop investigation and receipt verification modules and uses a pass-through observer for ordinary Tauri calls and Channel callbacks. The app includes the pinned worksheet runtime. A separate test executable prepared grants in a marked disposable home through the ordinary native grant and journal code. The original installation and conversation journal were outside both launches.

| Case | Packaged result |
| --- | --- |
| English and Hebrew count requests | Exact values 11, 28 and 45, three ordered Channel members and two credits after durable journal writes. Each final result followed a source-list check. |
| Conflict during the second checkpoint | Native SQLite rejected the previous revision. The first receipt survived and the complete result was withheld. The third member did not arrive. |
| Stop and grant revoke while a credit was pending | Each series cancelled after the first receipt. The committed prefix survived and later values remained withheld. |
| Unanswered first credit | Native timeout preserved the first value and renderer rechecked the source. The next member never arrived. |
| Cold resume | The second app launch reread the same journal and completed values 28 and 45 at offset one through exactly two ordinary queries. |

Both runs exited through the existing guarded native readiness marker. In the conflict trace, the second successful acknowledgment closes the series without admitting another member. The measured scope covers actual packaged WebView transport and production native code with a QA frontend entry. Production startup, window destruction and the release-signed distribution artifact remain separate qualification boundaries. [Sanitized event results](worksheet-webview-controls.json)
