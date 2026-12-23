import { createFileRoute } from "@tanstack/react-router";
import { z } from "zod";

import { Facilities } from "../../features/travel/Facilities";

const facilitiesSearchSchema = z.object({
  destinationId: z.string().optional(),
  destinationName: z.string().optional(),
  latitude: z.coerce.number().optional(),
  longitude: z.coerce.number().optional(),
});

export const Route = createFileRoute("/_authenticated/facilities")({
  validateSearch: (search) => facilitiesSearchSchema.parse(search),
  component: Facilities,
});
