import { createFileRoute } from "@tanstack/react-router";

import { SettingsPage } from "../../features/travel/Settings";

export const Route = createFileRoute("/_authenticated/settings")({
  component: SettingsPage,
});
