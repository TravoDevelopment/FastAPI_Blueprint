import { createFileRoute } from "@tanstack/react-router";

import { JobDetailsRoute } from "../../../features/travel/JobDetails";

export const Route = createFileRoute("/_authenticated/job/$jobId")({
  component: () => {
    const { jobId } = Route.useParams();
    return <JobDetailsRoute jobId={jobId} />;
  },
});
