// The overview graphic: how a pipeline gets built, as a small factory. factoryScene.ts draws it. It is a
// still picture for now, so there is no pause button. That appears once the scene is animated.

import { RiPauseLine, RiPlayLine } from "@remixicon/react"
import { useEffect, useRef, useState } from "react"

import { Button } from "@/components/tremor/Button"

import { animated, mountFactory } from "./factoryScene"

const reducedMotion = "(prefers-reduced-motion: reduce)"

export function FactoryGraphic() {
  const canvas = useRef<HTMLCanvasElement>(null)
  const factory = useRef<ReturnType<typeof mountFactory> | null>(null)
  // With reduced motion it starts still, and the reader can choose to play it.
  const [playing, setPlaying] = useState(() => animated && !window.matchMedia(reducedMotion).matches)

  useEffect(() => {
    if (!canvas.current) return
    const mounted = mountFactory(canvas.current)
    factory.current = mounted
    return () => mounted.destroy()
  }, [])
  useEffect(() => factory.current?.setPlaying(playing), [playing])
  useEffect(() => {
    if (!animated) return
    const query = window.matchMedia(reducedMotion)
    const follow = () => setPlaying(!query.matches)
    query.addEventListener("change", follow)
    return () => query.removeEventListener("change", follow)
  }, [])

  const Icon = playing ? RiPauseLine : RiPlayLine
  return (
    <figure className="relative mt-8">
      <canvas
        ref={canvas}
        role="img"
        aria-label="A small factory that builds a data pipeline, from left to right. A person defines the intent and puts the README on a tray. A robot adds data ingest. A person adds the business rules to the README. Robots add the transform and the export. A person approves the pipeline, and a truck takes it to main."
        className="block aspect-[1200/845] w-full"
      />
      {animated && (
        <Button
          variant="secondary"
          className="absolute right-0 bottom-0 size-9 p-0 shadow-none"
          aria-label={playing ? "Pause animation" : "Play animation"}
          onClick={() => setPlaying(!playing)}
        >
          <Icon className="size-4" aria-hidden />
        </Button>
      )}
    </figure>
  )
}
