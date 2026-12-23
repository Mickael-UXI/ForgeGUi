--!strict
-- Shapes of the cutscene data. Pure, so the configs can be read and checked outside the game.
-- Positions are in heights of the subject, relative to it (y from the ground, -z in front of it).
export type Shot = { at: number, eye: { number }, look: { number }, toEye: { number }?, toLook: { number }?, fov: number, ease: string? }
export type Cue = { at: number, kind: string, value: any? }
export type Script = { duration: number, shots: { Shot }, cues: { Cue }, bars: { string }? } -- bars: colors of the cinema bars, from the edge to the inside

return {}
