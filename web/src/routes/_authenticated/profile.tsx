import { createFileRoute } from "@tanstack/react-router";

import { Profile } from "../../features/travel/Profile";

export const Route = createFileRoute("/_authenticated/profile")({
  component: Profile,
});
