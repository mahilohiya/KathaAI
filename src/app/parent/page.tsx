import type { Metadata } from "next";
import { ParentDashboard } from "../../components/ParentDashboard";

export const metadata: Metadata = {
  title: "Parent dashboard · KathaAI",
};

export default function ParentPage() {
  return (
    <main className="mx-auto w-full max-w-5xl flex-1 px-6 py-12">
      <ParentDashboard />
    </main>
  );
}
