import { Suspense } from "react";
import { DataSkeleton } from "@/components/data-state";
import { InterviewsHub } from "@/components/interviews/interviews-hub";

export const metadata = { title: "Interviews" };

export default function Page() {
  // InterviewsHub reads the URL search parameters, which needs a Suspense boundary.
  return (
    <Suspense fallback={<DataSkeleton />}>
      <InterviewsHub />
    </Suspense>
  );
}
