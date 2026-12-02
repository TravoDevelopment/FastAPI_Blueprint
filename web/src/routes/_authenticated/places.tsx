import { createFileRoute } from "@tanstack/react-router";

import { Places } from "../../features/travel/Places";

export const Route = createFileRoute("/_authenticated/places")({
  component: Places,
});
