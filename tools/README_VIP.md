# Daily VIP result video
1. Rows for the day come from n8n data table `vip_posts` (Ac08hd7UtYo8gXZa, project ZelvZbOxfEOiu6Tl), filled by FMC VIP Bot.
2. Photos: run n8n workflow LyHCjBiEwpY6RTCQ (manual, trigger "Photo Request", body {"file_ids":[...]}) and decode `b64` from node "To Base64".
3. `python3 tools/vip_daily.py posts.json "15 Dec 2026" shorts/2026-12-15-vip-result.mp4`
4. Commit + push, then upload via Windsor (youtube upload_video, account 177117).

Owner's approved style since 16 Dec 2026, YouTube and TikTok: slow constant scroll, no jerks (replaces step 3's renderer):
`python3 tools/vip_scroll.py posts.json "16 Dec 2026" shorts/<D>-vip-result.mp4 shorts/<D>-vip-result-tiktok.mp4`
