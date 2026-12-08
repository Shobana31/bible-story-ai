# Bible Story AI – web app

React 19 + TypeScript (Vite), React Router and TanStack Query.

```bash
npm install
npm run dev        # http://localhost:5173 (proxies /api to the backend on :8001)
npm run typecheck  # tsc
npm run lint       # oxlint
npm run format     # prettier
npm run build      # production build in dist/
```

## Layout

```
src/
  api/        client.ts (fetch, JWT + refresh, ApiError), endpoints.ts, types.ts
  auth/       AuthContext (current user, login, register, logout)
  components/ Layout (nav, route guard), ui (scripture block, waiting panel, errors)
  lib/        labels, worksheet item fields and checks
  pages/      Home/dashboard, auth, new story, stories, worksheets, assistant
```

## Conventions

- **Scripture versus AI text.** Scripture always renders through `ScriptureBlock` or `MemoryVerse`, never inside AI text.
- **Test ids.** Interactive elements and key content carry `data-testid` for Playwright.
- **Server data.** It goes through React Query; query keys are `['stories', …]`, `['story', id]`, `['worksheets', …]` and `['worksheet', id]`.
- **Tokens.** They are kept in `localStorage` (`bsa.access` and `bsa.refresh`).
