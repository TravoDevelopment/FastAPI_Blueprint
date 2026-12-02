import { createFileRoute } from "@tanstack/react-router";

import { Facilities } from "../../features/travel/Facilities";

export const Route = createFileRoute("/_authenticated/facilities")({
  component: Facilities,
});
