// Friendly names for the generated API types. Run `npm run gen:api` after any API change.
import type { components } from "./schema";

type Schemas = components["schemas"];

export type Profile = Schemas["Profile"];
export type ProfileOut = Schemas["ProfileOut"];
export type ProfileCreate = Schemas["ProfileCreate"];
export type ProfileOptions = Schemas["ProfileOptions"];
export type Plan = Schemas["Plan"];
export type PlanOut = Schemas["PlanOut"];
export type PlanItem = Schemas["PlanItem"];
export type Session = Schemas["Session"];
export type Routine = Schemas["Routine"];
export type ExerciseOut = Schemas["ExerciseOut"];
export type WorkoutCreate = Schemas["WorkoutCreate"];
export type WorkoutEntry = Schemas["WorkoutEntry"];
export type StoredWorkout = Schemas["StoredWorkout"];
export type StoredAnalysis = Schemas["StoredAnalysis"];
export type ProgressSummary = Schemas["ProgressSummary"];
export type Recommendation = Schemas["Recommendation"];
export type JobOut = Schemas["JobOut"];
export type AnalysisResult = Schemas["AnalysisResult"];
export type AnalysisCatalog = Schemas["AnalysisCatalog"];
export type CheckResult = Schemas["CheckResult"];
export type RepInfo = Schemas["RepInfo"];
export type PoseTrack = Schemas["PoseTrack"];
export type SeriesData = Schemas["SeriesData"];
export type Pattern = PlanItem["pattern"];
export type CheckStatus = CheckResult["status"];
export type LiveSessionOut = Schemas["LiveSessionOut"];
export type LiveUpdate = Schemas["LiveUpdate"];
export type LiveResult = Schemas["LiveResult"];
export type LiveCue = Schemas["LiveCue"];
