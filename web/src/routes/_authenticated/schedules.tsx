import { createFileRoute } from "@tanstack/react-router";

import { Schedules } from "../../features/travel/Schedules";

export const Route = createFileRoute("/_authenticated/schedules")({
  component: Schedules,
});
