# Engineering Plan 04 — Multi-Platform Publishing & Webhook Automation

> **Plan ID**: `PLAN-04`  
> **Status**: **In Development (Partially Implemented)**  
> **Roadmap**: full 16:9 episode upload and playlist in Step 7; X/LinkedIn/Discord independent (section 3) (see [00_ROADMAP.md](00_ROADMAP.md)).
> **Target Modules**: [`studio/posting.py`](file:///E:/YouTube/Automation/Clipper/studio/posting.py), [`studio/accounts.py`](file:///E:/YouTube/Automation/Clipper/studio/accounts.py), [`studio/db.py`](file:///E:/YouTube/Automation/Clipper/studio/db.py)  
> **Estimated Effort**: 3 Days  

---

## 1. Executive Summary & Goals

Clipper currently supports OAuth2 publishing to YouTube Shorts, TikTok, and Instagram Reels. This plan expands publishing reach to professional and micro-blogging video feeds, and introduces automated event webhooks for Discord and Slack communities.

### Key Objectives:
1. **Twitter / X Video Integration**: Direct upload of 9:16 vertical video using Twitter API v2 chunked media upload.
2. **LinkedIn Video Integration**: Direct posting to LinkedIn personal feeds and company pages via the LinkedIn Assets API.
3. **Automated Event Webhooks**: Send Discord or Slack notifications when:
   - A video finishes processing with all clips ready.
   - A live stream spike trigger occurs.
   - A clip is successfully published to social media.
4. **Anti-Spam Rate Limiter**: Configurable time intervals (e.g., minimum 4 hours between posts) and daily posting quotas to protect channel reputation.

---

## 2. Publishing Workflow Architecture

```mermaid
flowchart TD
    A["Rendered Clip Approved"] --> B["Publishing Queue (studio/posting.py)"]
    B --> C{"Check Platform & Quotas"}
    C -->|YouTube| D["YouTube Data API v3 (video.upload)"]
    C -->|TikTok| E["TikTok Content Posting API"]
    C -->|Instagram| F["Meta Graph API (Reels Container)"]
    C -->|Twitter/X| G["Twitter API v2 (Chunked Media Upload)"]
    C -->|LinkedIn| H["LinkedIn Assets API (Chunked PUT)"]
    
    D --> I["Log Status in DB (publish_logs)"]
    E --> I
    F --> I
    G --> I
    H --> I
    
    I --> J["Trigger Outbound Webhooks"]
    J --> K["Discord Channel Notification (Thumbnail + Title + Link)"]
    J --> L["Slack Notification"]
```

---

## 3. Implementation Checklist

- [ ] **Step 1**: Register Twitter / X developer app and add OAuth2 endpoints in `studio/accounts.py`.
- [ ] **Step 2**: Implement chunked video upload (`INIT`, `APPEND`, `FINALIZE`) in `studio/posting.py`.
- [ ] **Step 3**: Add Discord Webhook URL input in **Settings $\to$ Notifications**.
- [ ] **Step 4**: Format Discord rich embed with clip thumbnail, AI hook title, and virality score.
- [ ] **Step 5**: Test multi-platform publishing and webhook delivery.

---

## 4. Audit vs. Codebase Reality

- **Implemented**: YouTube Shorts, Instagram Reels, and TikTok OAuth2 & upload (`accounts.py`, `posting.py`), rate-limited schedule queue (`_next_slot`), Discord & Telegram alerts + daily digest (`alerts.py`), and campaign auto-posting (`campaigns.py`).
- **Pending**: Twitter/X, LinkedIn, Slack, Discord rich embeds, `publish_logs` SQL table (currently `data/posts.json`), and exposing the hidden Settings UI tab for Discord/Telegram.

## Local Enhancement Scope (Full Animated Series)

1. **16:9 Full-Episode + Staggered Shorts Adapter**: Extend `posting.py` so completed animated episodes can publish as full 16:9 YouTube videos (without `#Shorts`) while staggering vertical teaser shorts across Shorts/Reels/TikTok.
2. **Local Episode Release Bundle & Discord Embed**: Export a self-contained local folder per episode (`master.mp4`, `.jpg` thumbnail, `.srt`, metadata `.json`) and send a rich Discord embed when overnight rendering finishes.
3. **Auto-Playlist Routing**: Automatically add newly published animated episodes to their per-series YouTube playlist using existing YouTube OAuth credentials.
