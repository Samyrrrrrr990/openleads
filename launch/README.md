# Launch kit (v4.5)

Everything needed to launch OpenLeads publicly. Nothing here is posted automatically:
each post goes out from your own accounts, and you edit it first.

## Status (2026-12-25)

95 stars, 25 forks. 6.0.0: `xray`, `uses`, `log`, `unmask`, `exposed`, `plan` and `apply`, with
browser pages for three of them. Each is its own post for its own community, in
`queue/2026-12-25.md`. The video is `video/lookup.mp4`. npm is still 5.6.1.

We planned a sixth, "which companies starred this repo". GitHub closed other people's
stargazer lists on 2026-06-30, so it can't be built.

## Status (2026-12-21)

92 stars, 25 forks. 5.29.0: who you already know, a one-question first run, a shorter
sidebar. Merged #46 (first PR from @devsoniclk) and Dependabot #42 to #45. Lists: osintrack
is now the top referrer, awesome-osint#1296 is merged and MobinX added us (108b5e5);
ronakganatra#103 was closed. npm is still 5.6.1.

The next posts and the numbers behind them are in `queue/2026-12-21.md`.

## Status (2026-12-04)

83 stars, 19 forks. Shipped 5.24.0 (`openleads customers yoursite.com`), 5.25.0 (Claude
Code plugin, customers in the app, AGENTS.md, llms.txt), 5.25.1 (cleaner quotes, new
README GIF) and 5.26.0 (`openleads lookalike`). npm is still 5.6.1 (EOTP).

Done today:
- [x] Live demo of the app on the website: https://samyrrrrrr990.github.io/openleads/demo/
      (invented data; linked from the README and the landing page).
- [x] README: leads with "give it your website", a new GIF (`launch/customers.tape`),
      live demo, Claude Code plugin and Add to Cursor buttons.
- [x] Repo description and topics: `claude-code`, `ai-agents` in; `python`, `gdpr` out.
- [x] List PRs: karanb192/awesome-claude-skills#913, BehiSecc/awesome-claude-skills#1789.
      Skipped: ComposioHQ (2,000+ open PRs, no merges since May), travisvn (no merges
      since January), ccplugins (PRs and issues turned off).
- [x] Fixed: "HVAC companies in Austin" returned every trade; each trade now searches
      its own tag.
- [x] Later the same day: 5.26.1 (Find more like this on a company, a website starter
      in Ask), 5.27.1 (`openleads customers-of competitor.com`, "who uses X" in Ask
      and the demo, MCP prompts, `/openleads:lookalike`). New GIF:
      `docs/assets/customers-of.gif` (`customers-of.tape`).
- [x] 5.28.0: `customers-of linear.app --watch` turns a competitor's new logo, case
      study or testimonial into a signal. A good third post: "know when your
      competitor lands a customer".

Waiting on you:
- [ ] **Show HN**, text in `queue/2026-12-04.md` (replaces the 12-02 draft).
- [ ] X and Bluesky posts in the same file, with `docs/assets/customers.gif`.
- [ ] npm: publish the latest (5.28.0) by hand with your passkey.
- [ ] At 100 stars: awesome-claude-code's web form (by hand).
- [ ] Claude plugin directory: submit at claude.ai/directory/manage, fields in
      `queue/2026-12-04.md`.
- [ ] **Glama** (unblocks punkpeye/awesome-mcp-servers#21418, the biggest MCP list):
      OpenLeads is already listed at https://glama.ai/mcp/servers/Samyrrrrrr990/openleads
      but unclaimed, with no release, so the PR's check waits. Sign in to Glama with
      GitHub, press Claim (`glama.json` names you as maintainer), then add this
      Dockerfile in Glama's admin tab (they only take it there):

      ```dockerfile
      FROM python:3.12-slim
      RUN pip install --no-cache-dir openleads
      ENV OPENLEADS_HOME=/data
      CMD ["openleads", "mcp"]
      ```

      Their check only needs the server to start and list its tools.
- [ ] e2b-dev/awesome-ai-agents#2138 asks for their CLA to be signed (a legal
      agreement, so yours to decide; the link is in the PR's bot comment).
- [x] Merged: TensorBlock/awesome-mcp-servers#7755. Also opened:
      MobinX/awesome-mcp-list#1687.

## Status (2026-12-02)

82 stars, 19 forks. Shipped 5.22.0 (Hacker News signals), 5.23.0 (morning signals
digest to Slack or Discord) and 5.23.1 (fixes, and a new README with a demo GIF from
`launch/demo.tape`). npm is still 5.6.1 (EOTP).

Done today:
- [x] List submissions: TensorBlock/awesome-mcp-servers#7755,
      e2b-dev/awesome-ai-agents#2138, slavakurilyak/awesome-ai-agents#1124 (their
      issue form). Skipped: RunaCapital (100+ stars and a company), Ibexoft (needs a
      custom domain), awesome-python-applications ("well-known" bar), and
      awesome-claude-code (100 stars; web form only, so by hand once we're there).
- [x] PyCoder's Weekly submission form; Console.dev tool-suggestion email.
- [x] Good first issues #39, #40, #41; shipped notes on RFC #37.

Waiting on you:
- [ ] **Show HN**, text in `queue/2026-12-02.md`.
- [ ] npm: publish 5.23.1 by hand with your passkey.
- [ ] SustVest's licensing email (Sept 16) has no reply in its thread.

## Status (2026-12-01)

82 stars, 19 forks. 5.6.2 is on PyPI and GitHub Releases, and the MCP Registry entry
was republished. It fixes the GitHub Action, which had failed to load on every tag
since 4.5.0. npm is still on 5.6.1: CI can't pass npm's 2FA (EOTP).

Done today:
- [x] PR #31 closed with thanks; its pre-send hook shipped in 5.3.0, as the
      contributor asked.
- [x] `ROADMAP.md` with five features, and RFC issues #34 to #38 (#34 and #36 pinned).
- [x] README: current app screenshots, "one tool instead of five subscriptions", the
      roadmap, and the Glama badge that awesome-mcp-servers now requires.
- [x] awesome-mcp-servers resubmitted with the badge: punkpeye/awesome-mcp-servers#21418
      (#16344 was closed for missing the Glama listing).
- [x] awesome-open-source-alternatives: listed (applied in their commit 4044313).

Waiting on you:
- [ ] npm 5.6.2: `cd npm && cp ../LICENSE LICENSE && npm publish --access public`
      (approve with your passkey in the browser).
- [ ] **Show HN** (never posted for 5.5): text in `queue/2026-12-01.md`.
- [ ] Reddit and X/Bluesky posts in the same file.
- [ ] Ship notes are dry runs until the X, Bluesky and dev.to secrets are set (see below).
- [ ] @xmejl asked on PR #26 whether there's a small paid maintenance task. Your call.

## Status (2026-11-12)

5.5.0 is out on PyPI, npm and GitHub Releases, and the new site is live. The HN and
Reddit plan with drafts is in [`campaign-5.5.md`](./campaign-5.5.md). Show HN goes out by
hand (Composio can't submit to HN); Reddit goes out through Composio, one sub a day,
after you approve each post.

## Status (2026-11-11)

Numbers today: 65 stars, 15 forks, 246 PyPI downloads in the last week (pypistats.org). Goal before charging: 1,000
stars. 5.3 ("Simple": `openleads "..."`, Today, ten commands) is built on branch
`plan/5.3-5.5`, waiting for your OK to merge and release.
5.4 (bring your own model) is on `feat/5.4-byom` and 5.5 (the app, forked from T3 Code)
on `feat/5.5-app`, each built on the one before and waiting for the same OK. The Show
HN post for 5.5 is drafted in [`show-hn-5.5.md`](./show-hn-5.5.md) with a 30-second demo
script; it is the launch to save the Show HN for.

Waiting on you:
- [ ] Say go for the 5.3.0 release (merge, tag, push; the release workflow does PyPI,
      GitHub Releases and the MCP Registry).
- [ ] npm is still on 5.0.0: `gh secret set NPM_TOKEN` with a fresh automation token.
- [ ] Ship notes: add `BLUESKY_HANDLE`, `BLUESKY_APP_PASSWORD`, `X_API_KEY`,
      `X_API_SECRET`, `X_ACCESS_TOKEN`, `X_ACCESS_SECRET` and `DEVTO_API_KEY` as repo
      secrets. Until then `ship-notes.yml` only does dry runs.
- [ ] Today's paste queue: `queue/2026-11-11.md` (r/coldemail, LinkedIn, X).
- [ ] Five license replies are drafted in `~/Desktop/email people/openleads-license-replies.md`.

## Status (2026-10-13)

Done:
- [x] v4.6.1 on PyPI and GitHub Releases, with the Workflows canvas and release notes.
- [x] README hero GIF (`docs/assets/workflows.gif`), website and docs links.
- [x] New site and docs live at https://samyrrrrrr990.github.io/openleads/
- [x] Repo homepage, description, and topics updated. Discussions on, with an
      announcement (#12) and a "show us what you found" thread (#13).
- [x] Listed in the official MCP Registry as `io.github.Samyrrrrrr990/openleads`
      (republished automatically after every release by `mcp-registry.yml`).
- [x] List PRs: punkpeye/awesome-mcp-servers#16344, jivoi/awesome-osint#1296,
      dariubs/awesome-lead-generation#34, diegoleme/awesome-open-source-alternatives#57.
- [x] Show HN submitted (item 50075263). It was auto-flagged because the account
      is new; the moderator email was sent to hn@ycombinator.com.
- [x] dev.to article published (marked AI-generated in dev.to's disclosure):
      https://dev.to/samyrrrrrr990/my-300-unit-tests-passed-while-my-lead-finder-returned-refund-policy-as-a-person-35b
- [x] Six starter issues (#14 to #19) labeled good first issue / help wanted.
- [x] Social preview set to site/og.png. Dependabot #1, #2, #8, #9 superseded by e1be7de.

Waiting on you:
- [ ] If HN restores the post, stay in the thread and answer comments yourself
      (HN asks for human replies).
- [ ] npm: set a fresh automation token (`gh secret set NPM_TOKEN`), or publish
      4.6.1 by hand from `npm/` (2FA needs your browser).
- [ ] Dependabot #10 (upload-artifact v7 in release.yml): bump download-artifact to
      match before merging.
- [ ] X thread (`x-thread.md`, attach `docs/assets/workflows.gif` to tweet 6).
- [ ] Hashnode / Medium: cross-post `article.md` with the dev.to URL as canonical.
- [ ] After 50 stars: OpenAlternative (also wants a custom domain, not github.io).
- [ ] Optional, paid: mcp.so listing ($39).
- [ ] Reddit, one sub per day (`reddit.md`). Read each sub's rules first.
- [ ] Product Hunt (`product-hunt.md`).
- [ ] awesome-selfhosted: they only accept human submissions, and the AGPL release
      is from 2026-10-07, so submit after 2027-02-07.

## 5.0 release (the workspace)

Releasing:
- [ ] Merge the 5.0 PR into `main` once CI is green.
- [ ] Tag it: `git tag v5.2.0 && git push origin v5.2.0` — or, without git, run
      **Actions → Tag release → Run workflow** on `main`, which tags the version in
      `pyproject.toml` and starts the Release workflow for it. The release workflow checks
      that the tag, `pyproject.toml`, `openleads/__init__.py` and `npm/package.json`
      agree, builds and checks the wheel (dashboard included), and creates the GitHub
      Release.
- [ ] PyPI publishes from that workflow if Trusted Publishing is on (repo variable
      `PYPI_TRUSTED_PUBLISHING=true`) or a `PYPI_API_TOKEN` secret is set.
- [ ] npm publishes from it if an `NPM_TOKEN` secret is set; otherwise
      `cd npm && npm publish --access public` by hand (2FA in the browser).
- [ ] `mcp-registry.yml` republishes `server.json` (now 5.2.0) after the release.

Announcing (each in its own words, as above):
- [ ] Discussions: a 5.0 announcement — the workspace, `openleads demo`, the Apollo
      comparison, and the four new dashboard screenshots in `docs/assets/`.
- [ ] Reply on the Show HN / dev.to threads only if people ask what changed.
- [ ] Re-record `demo.tape` against `openleads demo` for a dashboard GIF.
- [ ] The "Moving from Apollo" guide (`docs/from-apollo.md`) is the natural link
      for r/sales-style communities; read each sub's rules first.

## Launch order

1. **Tuesday–Thursday, 8–10am US Eastern:** Show HN (`show-hn.md`). Stay in the
   thread for 3 hours and answer every comment.
2. **Same day, 2h later:** X/Twitter thread (`x-thread.md`) and LinkedIn.
3. **Next day:** one Reddit post per day, not all at once (`reddit.md`).
4. **Same week:** submit to the lists in `lists.md`.
5. **Week after:** Product Hunt (`product-hunt.md`) once there's a GIF and some stars.

## What not to do

- Don't buy stars, use star-for-star exchanges, or ask people to upvote the HN
  post. GitHub's terms ban fake stars and HN penalises voting rings; either one can
  sink the launch.
- Don't post the same text everywhere. Each community gets its own angle below.
- Don't over-claim. The benchmark numbers are the pitch, and commenters will check them.
