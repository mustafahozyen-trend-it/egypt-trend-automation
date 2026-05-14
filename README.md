# Egypt Daily Trend Automation System

An end-to-end autonomous daily system that discovers trending topics in Egypt, selects the most viral-worthy trend, generates complete content packages (image + video + captions), and distributes them across Telegram and social media platforms.

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     DAILY PIPELINE                           │
├──────────┬──────────┬──────────┬──────────┬────────────────┤
│ Collect  │Normalize │  Score   │  Select  │  Safety Gate   │
│          │          │          │          │                │
│ Google   │ Dedup    │ Virality │ Top-10   │ Political      │
│ Twitter  │ Unify    │ Egypt    │ Filter   │ Legal          │
│ TikTok   │ Schema   │ Visual   │ Rank     │ IP/Brand       │
│ YouTube  │          │ Safety   │ Pick #1  │ Compliance     │
│ News     │          │ Meme     │          │                │
├──────────┴──────────┴──────────┴──────────┴────────────────┤
│                   CONTENT GENERATION                        │
├──────────┬──────────┬──────────────────────────────────────┤
│ Content  │  Image   │        Video Generation              │
│ Package  │ Gemini   │  Runway / Pika / Stability           │
│          │ Imagen   │  9:16 vertical, hook-first           │
│ Captions │ Retries  │  Scene structure, retries            │
│ Hashtags │ Fallback │                                      │
├──────────┴──────────┴──────────────────────────────────────┤
│                      DELIVERY                               │
├──────────┬──────────┬──────────┬──────────┬────────────────┤
│ Telegram │ Facebook │Instagram │  TikTok  │   Approval     │
│ Bot API  │Graph API │Graph API │Post API  │   Handler      │
│ Report   │ Photo    │ Reels    │ Video    │   (optional)   │
│ Image    │ Video    │ Photo    │ Manual   │                │
│ Video    │ Text     │          │ Fallback │                │
└──────────┴──────────┴──────────┴──────────┴────────────────┘
```

## Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure

```bash
# Copy config template
cp config.example.yaml config.yaml

# Copy secrets template
cp .env.example .env

# Edit .env with your API keys
# Edit config.yaml for preferences
```

### 3. Required API Keys

| Service | Key | Required | Notes |
|---------|-----|----------|-------|
| Telegram Bot | `TELEGRAM_BOT_TOKEN` | Yes | Create via @BotFather |
| Telegram Chat | `TELEGRAM_CHAT_ID` | Yes | Your channel/chat ID |
| Gemini API | `GEMINI_API_KEY` | Yes | For content + image generation |
| Video API | `VIDEO_API_KEY` | For video | Runway/Pika/Stability |
| SerpAPI | `SERPAPI_KEY` | Optional | Enhanced Google Trends |
| Twitter | `TWITTER_BEARER_TOKEN` | Optional | Twitter trend collection |
| YouTube | `YOUTUBE_API_KEY` | Optional | YouTube trend collection |

### 4. Run

```bash
# Test configuration
python main.py test

# Dry run (collect + analyze, no generation)
python main.py dry-run

# Production run
python main.py run

# Start daily scheduler
python main.py schedule

# Check status
python main.py status

# View platform capabilities
python main.py platforms
```

## CLI Commands

| Command | Description |
|---------|-------------|
| `run` | Execute the full pipeline once |
| `dry-run` | Collect and analyze trends without generating/publishing |
| `schedule` | Start the daily scheduler (runs at configured time) |
| `test` | Verify configuration and API connectivity |
| `status` | Show recent run history and system status |
| `platforms` | Display social platform capabilities and limitations |

## Docker Deployment

```bash
# Build and run
docker-compose up -d

# View logs
docker-compose logs -f

# Manual run inside container
docker-compose exec egypt-trends python main.py run
```

## Project Structure

```
egypt-trend-automation/
├── main.py                          # CLI entry point
├── config.example.yaml              # Configuration template
├── .env.example                     # Secrets template
├── requirements.txt                 # Python dependencies
├── pyproject.toml                   # Project metadata
├── Dockerfile                       # Docker build
├── docker-compose.yml               # Docker orchestration
├── src/
│   ├── __init__.py
│   ├── pipeline.py                  # Main pipeline orchestrator
│   ├── modules/
│   │   ├── config_manager.py        # Config + secrets management
│   │   ├── logger.py                # Structured logging with run IDs
│   │   ├── artifact_store.py        # Asset and data persistence
│   │   ├── research_collectors.py   # Multi-source trend collection
│   │   ├── signal_normalizer.py     # Data normalization + dedup
│   │   ├── trend_scoring.py         # Weighted multi-factor scoring
│   │   ├── trend_selector.py        # Trend selection + ranking
│   │   ├── safety_gate.py           # Content compliance checking
│   │   ├── content_generator.py     # AI content package generation
│   │   ├── image_generator.py       # Gemini/Imagen image generation
│   │   ├── video_generator.py       # Video generation (multi-provider)
│   │   ├── telegram_delivery.py     # Telegram bot delivery
│   │   ├── platform_publishers.py   # Social media publishing
│   │   ├── approval_handler.py      # Approval workflow management
│   │   └── scheduler.py             # Daily scheduling
│   └── utils/
│       ├── models.py                # Pydantic data models
│       └── retry.py                 # Retry utilities
├── artifacts/                       # Generated content storage
│   ├── runs/                        # Per-run data
│   ├── images/                      # Latest images
│   ├── videos/                      # Latest videos
│   └── reports/                     # Reports
├── logs/                            # Structured log files
└── tests/                           # Test suite
```

## Module Details

### Trend Intelligence
- **Research Collectors**: Parallel collection from Google Trends, Twitter/X, TikTok Creative Center, YouTube Trending, and news feeds
- **Signal Normalizer**: Deduplication, unified schema, volume normalization, source-reliability weighting
- **Trend Scoring**: Weighted scoring across virality (0.25), Egypt relevance (0.25), visual potential (0.15), safety (0.15), memeability (0.10), audience fit (0.10)
- **Trend Selector**: Filters by minimum score, safety threshold, visual minimum, confidence minimum

### Content Generation
- **Content Generator**: Uses Gemini API to generate hooks, captions (AR+EN), hashtags, image/video prompts with Egyptian dialect support
- **Image Generator**: Gemini Imagen API with progressive prompt simplification on failure
- **Video Generator**: Multi-provider support (Runway Gen-4, Pika, Stability AI) with 9:16 vertical format

### Safety & Compliance
Checks for: political sensitivity, religious controversy, legal/IP violations, explicit content, misinformation, impersonation. Configurable strictness (low/medium/high).

### Social Publishing (Honest Capabilities)

| Platform | API Status | Capabilities | Limitations |
|----------|-----------|--------------|-------------|
| **Facebook** | Supported | Photo, video, text posts via Graph API | Requires Page Access Token |
| **Instagram** | Supported | Photo feed, Reels via Content Publishing API | Media must be at public URL |
| **TikTok** | Partial | Video upload via Content Posting API | Requires approved developer app; fallback to manual upload |

### Approval Workflow
When `approval_mode: true`:
1. Content preview sent to Telegram (image + video + details)
2. Bot waits for `/approve {run_id}` or `/reject {run_id}`
3. Configurable timeout (default: 120 minutes)

## Configuration

### config.yaml Key Settings

```yaml
schedule:
  cron: "0 8 * * *"        # Daily at 8 AM
  timezone: "Africa/Cairo"

scoring:
  weights:
    virality: 0.25
    egypt_relevance: 0.25
    visual_potential: 0.15
    safety: 0.15
    memeability: 0.10
    audience_fit: 0.10
  minimum_score: 0.4
  safety_threshold: 0.7

approval:
  mode: false               # Set true for manual approval

safety:
  strictness: "high"        # low | medium | high
```

## License

MIT
#   e g y p t - t r e n d - a u t o m a t i o n  
 