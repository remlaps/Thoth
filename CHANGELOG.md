# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.15-beta] - 2026-12-22
### Added
- **Flexible whitelist/blacklist sources**: Whitelisting and blacklisting now each support both private (local file) and public (registry account) data.
  - Whitelist: private `AUTHOR_WHITELIST_FILE` plus optional public followed accounts via `WHITELIST_FOLLOWED_ENABLED`.
  - Blacklist: private `AUTHOR_BLACKLIST_FILE` plus optional public muted accounts via `BLACKLIST_MUTED_ENABLED`.
- **Power-up option**: Added `FULL_POWER_UP` in `[BLOG]` (`config/config.template`). When `True`, Thoth's own posts and replies are configured for a 100% Steem Power payout (`percent_steem_dollars = 0`); when `False` (default), the network default 50% liquid / 50% power-up split applies (`percent_steem_dollars = 10000`). Documented in `INSTALLATION.md`.

### Changed
- **Versioning**: Updated code version and status to 0.1.15-beta.

## [0.1.14-beta] - 2026-09-20
### Added
- **Installation & Configuration Guide**: Added `INSTALLATION.md`, a consolidated guide covering prerequisites, installation steps, environment variables/secrets, a full parameter reference, beneficiary constraints, and troubleshooting. It carries an explicit disclaimer that the installation instructions are **untested** end-to-end.
- **README**: Added a "data dignity for creators" point to the "Why Thoth?" section, tying Thoth's beneficiary reward model to Jaron Lanier's "data dignity" concept.

### Changed
- **Configuration Template**: Refreshed `config/config.template` — updated the Gemini `LLM_MODEL` list, enabled `LLM_ENABLE_MODEL_SWITCHING` and median-reputation scoring by default, and revised screening/scoring defaults.
- **Documentation**: Replaced the contents of `docs/configDocumentation.md` with a pointer to `INSTALLATION.md`.
- **Versioning**: Updated code version and status to 0.1.14-beta.

## [0.1.13-beta] - 2026-07-12
### Fixed
- **SSL Certificate Verification**: Resolved `CERTIFICATE_VERIFY_FAILED` errors when fetching community members and resteem data from `sds.steemworld.org`. Python's default SSL CA bundle was outdated, causing `urllib.request.urlopen()` to reject the server's certificate as expired. Fixed by configuring `ssl.create_default_context(cafile=certifi.where())` for all SDS API calls in `communityValidation.py` and `contentScoring.py`.

## [0.1.12-beta] - 2026-04-20
### Changed
- **AI Prompts**: Refined System and User curation prompts to enhance evaluation accuracy and thematic consistency in post summaries. These changes were validated through several weeks of testing.
- **Versioning**: Updated code version and status to 0.1.12-beta.

## [0.1.11] - 2026-04-15
### Added
- **New Stream Type**: Introduced `TIME_WEIGHTED_RANDOM` in `main.py`, allowing users to bias block selection toward recent activity via the new `STREAM_TIME_WEIGHT` configuration setting.
### Changed
- **AI Model Parameters**: Standardized baseline parameters (`temperature` 0.7, `top_p` 0.9) and refined ArliAI-specific settings (`min_p` 0.05) to improve the creative quality of curation summaries and introductions.
- **Prompt Construction**: Simplified `promptHelper.py` by standardizing on System/User role separation for all providers, removing legacy message-merging logic used for specific model combinations.
- **Logic Refactoring**: Consistently implemented payload construction within the model-selection loops in `aiCurator.py` and `aiIntro.py`.
### Fixed
- **AI Response Cleaning**: Resolved a logic error in regex post-processing where reasoning blocks (`<thought>` tags) were being stripped from the raw response instead of the intermediate cleaned string, ensuring reliable removal of internal AI thoughts.

## [0.1.10] - 2026-04-13
### Added
- **Diagnostics Tool**: Completely rebuilt `tools/checkValidation.py` from the ground up to use the production `HybridScreening` engine.
  - Supports both `@author` (checks latest post) and `@author/permlink` targets.
  - Provides a comprehensive "Author Status Summary" including eligibility checks, history usage, and wallet flags.
  - Displays detailed score breakdowns for Author, Content, and Engagement quality metrics.
  - Injects dummy keys to allow diagnostic runs without active private keys or LLM API access.
### Changed
- **Blockchain Connectivity**: Standardized all Steem connections to use the `initialize_steem_with_retry` helper, ensuring the `STEEM_API` configuration is respected globally and improving resilience against transient network errors.
- **Helper Functions**: Updated `initialize_steem_with_retry` in `steemHelpers.py` to support signing keys for posting and voting operations.
- **Diagnostic Tool**: `checkValidation.py` now explicitly re-fetches full post content using `get_content` after identifying the latest post by an author. This resolves an issue where `net_votes` and other engagement metrics were reported as 0 due to stale data from `get_discussions_by_author_before_date` summary calls.
- **Content Scoring**: Enhanced `contentScoring.py` to robustly calculate `net_votes`. If `net_votes` is reported as 0 but `active_votes` are present, the count of `active_votes` is used as a fallback.
- **Blockchain Connectivity**: `STEEM_API` now supports comma-separated lists of nodes, restoring failover capabilities while maintaining standardization.

### Fixed
- **Connection Stability**: Fixed a frequent crash caused by a bug in the `steem-python` library (`UnboundLocalError: cannot access local variable 'error'`) by wrapping connection logic in a robust retry mechanism.
- **Posting Logic**: Resolved RPC errors during broadcast by removing conflicting extension initializations in `comment_options`.
- **Beneficiary Handling**: Prevented "Zero Weight" rejections by filtering out accounts with no assigned weight.
- **Beneficiary Limits**: Updated `ConfigValidator` and `replyHelper.py` to strictly enforce the Steem blockchain's 8-beneficiary limit.
- **Wallet Validation**: Resolved issue where delegations to uncounted services (e.g., steem-atlas) were still being penalized.
  - Implemented robust name normalization for the `UNCOUNTED_DELEGATEE_FILE` list (lowercase matching and `@` prefix removal).
  - Updated `MIN_UNDELEGATED_SP` check to treat "safe" delegations (Thoth + Uncounted list) as part of the author's available skin-in-the-game.
  - Fixed case-sensitivity when matching the Thoth posting account in delegation lists.
- **Content Logic**: Fixed `KeyError` crashes in the scoring engine when blockchain data (e.g., `net_votes`, `children`) is missing or malformed by implementing safe defaults.
- **Content Logic**: Fixed a crash in the `isEdit` rule that occurred when the post body was absent.
- **Maintenance**: Updated `checkValidation.py` to use timezone-aware UTC objects, resolving Python deprecation warnings.
- **Authentication**: Ensured background voting threads correctly inherit signing authority (either via `UNLOCK` environment variable or explicit `POSTING_KEY`).
- **Robustness**: Updated `vote_in_background` signatures in `postHelper.py` and `replyHelper.py` to support passing keys to the retry-enabled Steem initializer.

## [0.1.9] - 2026-04-09
### Added
- **Feed Reach Screening System**: New rule in hybrid screening sequence based on post visibility metrics
  - Configurable minimum feed reach threshold in `ENGAGEMENT` section
  - Calculates potential audience: author followers + resteem followers + community members
  - Automatic statistics tracking for rejections
  - Configurable enable/disable switch

- **SDS API Integrations**:
  - Community member lookup using `communities_api/getCommunitySubscribers` endpoint
  - Resteemer lookup using `post_resteems_api/getResteems` endpoint
  - Supports up to 1000 entries per request
  - Proper error handling and graceful degradation

### Optimized
- **Feed Reach Caching**: Implemented intelligent caching to avoid duplicate calculations
  - Feed reach is calculated only once per post
  - Automatically invalidated when moving to new post
  - Eliminates redundant network API calls

## [Unreleased]
### Added

## [0.1.8] - 2026-04-04
### Added
- Implemented a two-tiered Blurt inactivity screening system: a hard minimum cutoff (`MIN_BLURT_INACTIVITY_HARD`) for instant rejection, and a scaled scoring component (`TARGET_BLURT_INACTIVITY_DAYS`, `MAX_BLURT_INACTIVITY_SCORE`) for rewarding longer inactivity on the platform.
- Added support for Blurt node RPC calls (`condenser_api.get_accounts`) to verify cross-platform activity.
- Updated the `checkValidation.py` test tool to output Blurt activity metrics.

### Changed
- Renamed `LAST_BLURT_ACTIVITY_AGE` to `MIN_BLURT_INACTIVITY_HARD` to maintain consistency with the Hive configuration naming conventions.
- Updated hybrid screening rule evaluations to incorporate the new Blurt inactivity metrics.
- Refactored `hiveInactiveDays` and `blurtInactiveDays` into a unified `remoteInactiveDays` function to eliminate redundant code while preserving independent configuration thresholds for each blockchain.
- Combined `getLastHiveActivityDate` and `getLastBlurtActivityDate` into a single parameterized `getLastRemoteActivityDate` function.

## [0.1.7] - 2026-04-03
### Added
- Added `SKIP_ONCHAIN_HISTORY` configuration option in the `[HISTORY]` section to optionally disable saving the curation history linked list on the blockchain via `custom_json`.

### Changed
- Gemma4 uses \<thought\> tags instad of \<think\> tags.  Added code to strip them from the AI response.

## [0.1.6] - 2026-03-28
### Added
- Integrated `linkedListOnSteem` library to record Thoth's run history, state, and curated article metadata immutably on the Steem blockchain using `custom_json` transactions.

### Changed

### Fixed
- Fixed an issue where historical post curation limits (`MAX_AUTHOR_PER_DAY`, `MAX_AUTHOR_PER_WEEK`, and 30-day post duplication) were not being enforced because successful curations were not being saved to the local SQLite database. Thoth now correctly persists this history after successfully broadcasting to the blockchain.

## [0.1.5] - 2026-03-24
### Added
- Implemented dynamic screening for DMCA/copyright claims by automatically fetching and caching Steemit Condenser's official DMCA blocklist from GitHub once per run.
- Added a hard rejection rule for posts that have been replaced with frontend DMCA/takedown notices (e.g., "This post is not available due to a copyright claim.").
- Added a hard minimum reputation check (`MIN_REPUTATION`) to the hybrid screening rules that bypasses scoring entirely for low-reputation authors.
- Added a hard rejection rule for Steem inactivity to instantly reject posts if the author has been inactive for more than `MAX_INACTIVITY_DAYS`.

### Changed
- Updated the author activity scoring component to scale linearly from maximum points at 0 days of inactivity down to exactly 0 points at the `MAX_INACTIVITY_DAYS` limit.

### Fixed
- Fixed an issue where model switching would not trigger on `503` errors if the API provider returned non-JSON responses or differently formatted error messages. Thoth now robustly handles `500`, `502`, `503`, and `504` HTTP status codes as rate limits to properly activate fallback models.
- Fixed an issue where Thoth evaluated and logged the original, unedited version of posts. All screening, AI evaluation, and reporting now properly refer to the final updated state of the post.
- Fixed a silent configuration bug where the hard minimum word count check could temporarily default to 0 words. The check is now natively enforced within the hybrid screening sequence using globally verified configuration objects.
- Upgraded the `word_count` function to use regular expressions to count actual alphanumeric words, preventing Markdown formatting (like tables and URLs) from falsely inflating the length count and tricking the `MIN_WORDS_HARD` check.
- Updated the dynamic reputation scoring calculation to scale its baseline from the `MIN_REPUTATION` threshold rather than a hardcoded base of 25.

## [0.1.4] - 2026-03-21
### Changed
- Synchronized logging in `walletValidation.py` and `authorValidation.py` by replacing standard `print()` statements with the `logging` module to prevent asynchronous console buffering issues.

## [0.1.3] - 2026-03-21
### Added
- Implemented a two-tiered Hive inactivity screening system: a hard minimum cutoff (`MIN_HIVE_INACTIVITY_HARD`) for instant rejection, and a scaled scoring component (`TARGET_HIVE_INACTIVITY_DAYS`, `MAX_HIVE_INACTIVITY_SCORE`) for rewarding longer inactivity.
- Added automated truncation for post bodies to ~30,000 characters when using ArliAI to prevent exceeding their new 12K context limit.
- Added explicit start/finish log markers for the AI curation and intro generation processes to track progress.
- `DRY_RUN` configuration parameter in the `[STEEM]` section to skip blockchain posting, replying, and voting.
- `SKIP_AI_CURATION` configuration parameter in the `[LLM]` section to bypass LLM API calls and generate placeholder text instead.
- `StatsTracker` system (`src/statsTracker.py`) to collect and report detailed run statistics, including rejection reasons and score distributions.
- Resteems are now included in the engagement score calculation.
- End-of-run statistical report is now printed to the console and appended to `output.html`.
- Hybrid screening system combining rule-based and score-based evaluation
- 7 hard constraint rules that take precedence over content scores:
  - Blacklisted authors (absolute exclusion regardless of score)
  - Whitelisted authors (conditional acceptance unless below word count)
  - Hive inactivity screening (LAST_HIVE_ACTIVITY_AGE configuration)
  - Delegation screening (MAX_SCREENED_DELEGATION_PCT configuration)
  - Language validation (LANGUAGE configuration)
  - Blacklisted tags screening (EXCLUDE_TAGS configuration)
  - Word count minimum enforcement (MIN_WORDS_HARD configuration)
- Enhanced author quality scoring with advanced follower metrics:
  - Followers per month (normalized growth rate, 0-20 points)
  - Adjusted followers per month (with half-life decay, 0-25 points)
- New `src/hybridScreening.py` module with HybridScreening class
- Comprehensive verification script `tools/verify_hybrid_implementation.py`
- Enhanced testing script `tools/test_enhanced_content_scoring.py`
- Rule-based early rejection for performance optimization
- Configurable maximum scores for all author and content evaluation components added to the `[SCORING]` section.
- `ENABLE_MEDIAN_REP_SCORING` configuration parameter added to optionally toggle the computationally expensive median follower reputation check.
- In-memory caching for `getMedianFollowerRep` across posts by the same author to minimize redundant API calls.
- Integrated `influence_ratio` metric (followers/following) into author scoring, complete with Laplace smoothing to provide a grace period for brand new authors.

### Changed
- Synchronized logging in `main.py` and `hybridScreening.py` by replacing standard `print()` statements with `logging.info()` to prevent async console buffering issues.
- Optimized AI prompt payloads for ArliAI's shift to `Qwen3.5-27B-Derestricted` models (removed `extra_body`, lowered repetition penalties to `0.3`, and standardized the early termination parameter to `"stop"`).
- Status changed from Beta to Stable for the 0.1.3 release.
- Renamed all `ARLIAI` configuration parameters to use a generic `LLM` prefix (e.g., `LLM_API_KEY`, `LLM_MODEL`) to better reflect support for multiple AI providers.
- The hard minimum word count check is now the first rule executed in the screening process for significant performance improvement.
- The engagement scoring logic in `contentScoring.py` was refactored to use a configurable weighted-average model based on settings in `config.ini`.
- The `_score_language` check now correctly references the soft minimum word count (`MIN_WORDS`) from the configuration.
- Updated `HYBRID_SCREENING_IMPLEMENTATION.md` to reflect the new rule order and other scoring enhancements.
- Content scoring system now uses sophisticated follower metrics from authorValidation.py
- Main curation loop updated to use HybridScreening instead of ContentScorer
- Author scoring rebalanced to incorporate growth and quality metrics
- Configuration values dynamically loaded (no hard-coded thresholds)
- Enhanced logging with detailed screening reasons and rule types
- Optimized rule-based screening order in `hybridScreening.py` to implement a "Fail-Fast" strategy: cheap local checks (word count, language, tags) now run before expensive network checks (blacklist, wallet, history).
- Updated `verify_hybrid_implementation.py` to verify the exact execution order of screening rules.
- Refactored `test_hybrid_screening.py` to use extensive Mocking, ensuring unit tests verify specific logic in isolation regardless of the new optimization order.
- Replaced hard-coded scoring discontinuities (e.g., word count length cliffs) with continuous formulas for smoother, fairer evaluations.
- Rescaled the Median Follower Reputation scoring to map dynamically between a reputation range of 30 and 60 (previously assumed 0-80).

### Fixed
- **Crash Fix**: Removed unsupported `extra_body` chat template arguments that were causing `502 Bad Gateway` crashes on the ArliAI API.
- **Crash Fix**: Added safe parsing for `null` JSON API responses when stop sequences trigger on the very first generated token (now correctly interprets as an implicit AI rejection).
- **Accuracy Issue**: The hard minimum word count check now correctly strips HTML and Markdown before counting words, preventing short posts with long URLs from sneaking past the filter.
- **Logging**: Missing author and permlink context in AI response warnings has been restored.
- **Major Performance Issue**: Made the `getMedianFollowerRep` calculation conditionally optional (default: False) to prevent extreme slowdowns and API spam.
- **Performance Issue**: Replaced inefficient `len(account.get_followers())` with the fast `get_follow_count` API call to get follower counts.
- **Performance Issue**: Eliminated a redundant `get_content` API call by passing the post object from the screening stage to the scoring stage.
- **Accuracy Issue**: Word count for scoring now correctly strips HTML and Markdown, leading to more accurate content length scores.
- **Accuracy Issue**: Tag extraction logic safely parses `json_metadata` when the Steem API returns it as a serialized JSON string rather than a dictionary.
- **Accuracy Issue**: Corrected median follower reputation calculation to utilize the API's pre-normalized values instead of inadvertently re-applying `log10` math.
- **Redundancy**: Streamlined date parsing in `contentScoring.py` into a robust `_parse_steem_date` helper method.
- Performance issues by avoiding scoring calculations for rule-violating content
- Inconsistent author quality assessment with basic follower counts
- Rule precedence logic to ensure hard constraints override scores

## [0.1.1] - 2026-02-28
### Addded
- Version info
- Changelog

### Changed
- Performance improvements:
   - get accounts in batches, instead of one at a time
   - Add a hard limit for minimum word count
   - Eliminate redundant Steem API calls

## [0.1.0] - 2025-02-24
### Added
- Initial Beta release.
- Core curation loop with Steem blockchain integration.
- LLM-based content evaluation using ArliAI/Gemini.
- Automatic model switching for API rate limit resilience.
- Configurable beneficiary reward structure ("Thoth's Flywheel").
- `src/version.py` for centralized version tracking.
- Configuration validation logic to prevent runtime errors.

### Changed
- Updated `main.py` to display version information on startup.## [0.1.3] - 2026-03-21
### Added
- Implemented a two-tiered Hive inactivity screening system: a hard minimum cutoff (`MIN_HIVE_INACTIVITY_HARD`) for instant rejection, and a scaled scoring component (`TARGET_HIVE_INACTIVITY_DAYS`, `MAX_HIVE_INACTIVITY_SCORE`) for rewarding longer inactivity.
- Added automated truncation for post bodies to ~30,000 characters when using ArliAI to prevent exceeding their new 12K context limit.
- Added explicit start/finish log markers for the AI curation and intro generation processes to track progress.
- `DRY_RUN` configuration parameter in the `[STEEM]` section to skip blockchain posting, replying, and voting.
- `SKIP_AI_CURATION` configuration parameter in the `[LLM]` section to bypass LLM API calls and generate placeholder text instead.
- `StatsTracker` system (`src/statsTracker.py`) to collect and report detailed run statistics, including rejection reasons and score distributions.
- Resteems are now included in the engagement score calculation.
- End-of-run statistical report is now printed to the console and appended to `output.html`.
- Hybrid screening system combining rule-based and score-based evaluation
- 7 hard constraint rules that take precedence over content scores:
  - Blacklisted authors (absolute exclusion regardless of score)
  - Whitelisted authors (conditional acceptance unless below word count)
  - Hive inactivity screening (LAST_HIVE_ACTIVITY_AGE configuration)
  - Delegation screening (MAX_SCREENED_DELEGATION_PCT configuration)
  - Language validation (LANGUAGE configuration)
  - Blacklisted tags screening (EXCLUDE_TAGS configuration)
  - Word count minimum enforcement (MIN_WORDS_HARD configuration)
- Enhanced author quality scoring with advanced follower metrics:
  - Followers per month (normalized growth rate, 0-20 points)
  - Adjusted followers per month (with half-life decay, 0-25 points)
- New `src/hybridScreening.py` module with HybridScreening class
- Comprehensive verification script `tools/verify_hybrid_implementation.py`
- Enhanced testing script `tools/test_enhanced_content_scoring.py`
- Rule-based early rejection for performance optimization
- Configurable maximum scores for all author and content evaluation components added to the `[SCORING]` section.
- `ENABLE_MEDIAN_REP_SCORING` configuration parameter added to optionally toggle the computationally expensive median follower reputation check.
- In-memory caching for `getMedianFollowerRep` across posts by the same author to minimize redundant API calls.
- Integrated `influence_ratio` metric (followers/following) into author scoring, complete with Laplace smoothing to provide a grace period for brand new authors.

### Changed
- Synchronized logging in `main.py` and `hybridScreening.py` by replacing standard `print()` statements with `logging.info()` to prevent async console buffering issues.
- Optimized AI prompt payloads for ArliAI's shift to `Qwen3.5-27B-Derestricted` models (removed `extra_body`, lowered repetition penalties to `0.3`, and standardized the early termination parameter to `"stop"`).
- Status changed from Beta to Stable for the 0.1.3 release.
- Renamed all `ARLIAI` configuration parameters to use a generic `LLM` prefix (e.g., `LLM_API_KEY`, `LLM_MODEL`) to better reflect support for multiple AI providers.
- The hard minimum word count check is now the first rule executed in the screening process for significant performance improvement.
- The engagement scoring logic in `contentScoring.py` was refactored to use a configurable weighted-average model based on settings in `config.ini`.
- The `_score_language` check now correctly references the soft minimum word count (`MIN_WORDS`) from the configuration.
- Updated `HYBRID_SCREENING_IMPLEMENTATION.md` to reflect the new rule order and other scoring enhancements.
- Content scoring system now uses sophisticated follower metrics from authorValidation.py
- Main curation loop updated to use HybridScreening instead of ContentScorer
- Author scoring rebalanced to incorporate growth and quality metrics
- Configuration values dynamically loaded (no hard-coded thresholds)
- Enhanced logging with detailed screening reasons and rule types
- Optimized rule-based screening order in `hybridScreening.py` to implement a "Fail-Fast" strategy: cheap local checks (word count, language, tags) now run before expensive network checks (blacklist, wallet, history).
- Updated `verify_hybrid_implementation.py` to verify the exact execution order of screening rules.
- Refactored `test_hybrid_screening.py` to use extensive Mocking, ensuring unit tests verify specific logic in isolation regardless of the new optimization order.
- Replaced hard-coded scoring discontinuities (e.g., word count length cliffs) with continuous formulas for smoother, fairer evaluations.
- Rescaled the Median Follower Reputation scoring to map dynamically between a reputation range of 30 and 60 (previously assumed 0-80).

### Fixed
- **Crash Fix**: Removed unsupported `extra_body` chat template arguments that were causing `502 Bad Gateway` crashes on the ArliAI API.
- **Crash Fix**: Added safe parsing for `null` JSON API responses when stop sequences trigger on the very first generated token (now correctly interprets as an implicit AI rejection).
- **Accuracy Issue**: The hard minimum word count check now correctly strips HTML and Markdown before counting words, preventing short posts with long URLs from sneaking past the filter.
- **Logging**: Missing author and permlink context in AI response warnings has been restored.
- **Major Performance Issue**: Made the `getMedianFollowerRep` calculation conditionally optional (default: False) to prevent extreme slowdowns and API spam.
- **Performance Issue**: Replaced inefficient `len(account.get_followers())` with the fast `get_follow_count` API call to get follower counts.
- **Performance Issue**: Eliminated a redundant `get_content` API call by passing the post object from the screening stage to the scoring stage.
- **Accuracy Issue**: Word count for scoring now correctly strips HTML and Markdown, leading to more accurate content length scores.
- **Accuracy Issue**: Tag extraction logic safely parses `json_metadata` when the Steem API returns it as a serialized JSON string rather than a dictionary.
- **Accuracy Issue**: Corrected median follower reputation calculation to utilize the API's pre-normalized values instead of inadvertently re-applying `log10` math.
- **Redundancy**: Streamlined date parsing in `contentScoring.py` into a robust `_parse_steem_date` helper method.
- Performance issues by avoiding scoring calculations for rule-violating content
- Inconsistent author quality assessment with basic follower counts
- Rule precedence logic to ensure hard constraints override scores

## [0.1.1] - 2026-02-28
### Addded
- Version info
- Changelog

### Changed
- Performance improvements:
   - get accounts in batches, instead of one at a time
   - Add a hard limit for minimum word count
   - Eliminate redundant Steem API calls

## [0.1.0] - 2025-02-24
### Added
- Initial Beta release.
- Core curation loop with Steem blockchain integration.
- LLM-based content evaluation using ArliAI/Gemini.
- Automatic model switching for API rate limit resilience.
- Configurable beneficiary reward structure ("Thoth's Flywheel").
- `src/version.py` for centralized version tracking.
- Configuration validation logic to prevent runtime errors.

### Changed
- Updated `main.py` to display version information on startup.