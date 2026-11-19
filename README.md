This is a [Next.js](https://nextjs.org) project bootstrapped with [`create-next-app`](https://nextjs.org/docs/app/api-reference/cli/create-next-app).

## Getting Started

First, run the development server:

```bash
npm run dev
# or
yarn dev
# or
pnpm dev
# or
bun dev
```

Open [http://localhost:3000](http://localhost:3000) with your browser to see the result.

## Running KathaAI

The interface and story preferences are in English. Story titles, narration, and choices are generated in Hindi (Devanagari).

1. Install frontend dependencies:
   ```bash
   npm install
   ```

2. Create a Python environment and install the backend:
   ```powershell
   py -3.10 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   ```

3. Copy `.env.example` to `.env` and place your Google Gemini API key in `GEMINI_API_KEY`.
   Obtain a key from Google AI Studio: https://aistudio.google.com/apikey

4. Start the backend:
   ```bash
   npm run dev:backend
   ```

5. Start the frontend in a second terminal:
   ```bash
   npm run dev
   ```

Open http://localhost:3000. The API runs at http://localhost:8001. Stories require Gemini; if Gemini is unavailable, the app shows an error instead of returning offline story text. Restart the backend after Python code changes.

You can start editing the page by modifying `app/page.tsx`. The page auto-updates as you edit the file.

This project uses [`next/font`](https://nextjs.org/docs/app/building-your-application/optimizing/fonts) to automatically optimize and load [Geist](https://vercel.com/font), a new font family for Vercel.

## Learn More

To learn more about Next.js, take a look at the following resources:

- [Next.js Documentation](https://nextjs.org/docs) - learn about Next.js features and API.
- [Learn Next.js](https://nextjs.org/learn) - an interactive Next.js tutorial.

You can check out [the Next.js GitHub repository](https://github.com/vercel/next.js) - your feedback and contributions are welcome!

## Deploy on Vercel

The easiest way to deploy your Next.js app is to use the [Vercel Platform](https://vercel.com/new?utm_medium=default-template&filter=next.js&utm_source=create-next-app&utm_campaign=create-next-app-readme) from the creators of Next.js.

Check out our [Next.js deployment documentation](https://nextjs.org/docs/app/building-your-application/deploying) for more details.
