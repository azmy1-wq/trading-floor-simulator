import { Pause, Play, RotateCcw, SkipBack, SkipForward, Volume2, VolumeX } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { topicOf } from "./topics";
import type { VideoLesson } from "./api";

/** Address of the player to embed. Null for a video file, which the browser plays itself. */
export function embedAddress(url: string): string | null {
  const { hostname, pathname, searchParams } = new URL(url);
  const last = pathname.split("/").filter(Boolean).at(-1) ?? "";
  // This host of YouTube sets no cookie before the video starts.
  if (hostname === "youtu.be") return `https://www.youtube-nocookie.com/embed/${encodeURIComponent(last)}`;
  if (/(^|\.)youtube(-nocookie)?\.com$/.test(hostname)) return `https://www.youtube-nocookie.com/embed/${encodeURIComponent(searchParams.get("v") ?? last)}`;
  if (/(^|\.)vimeo\.com$/.test(hostname)) return `https://player.vimeo.com/video/${encodeURIComponent(last)}`;
  return null;
}

const WORDS_PER_SECOND = 2.7;
const TICK = 100;
const speaker = () => (typeof speechSynthesis === "undefined" ? null : speechSynthesis);

/** While a lesson has no video, its text plays as slides, with a voice if the reader wants one. */
function Slides({ lesson, onEnd }: { lesson: VideoLesson; onEnd: () => void }) {
  const slides = useMemo(() => lesson.transcript.split(/\n\s*\n/).filter(Boolean), [lesson.transcript]);
  const lengths = useMemo(() => slides.map((slide) => Math.max(4, slide.split(/\s+/).length / WORDS_PER_SECOND) * 1000), [slides]);
  const [index, setIndex] = useState(0);
  const [elapsed, setElapsed] = useState(0);
  const [isPlaying, setIsPlaying] = useState(false);
  const [hasStarted, setHasStarted] = useState(false);
  const [hasVoice, setHasVoice] = useState(false);
  const length = lengths[index] ?? 1;
  const isLast = index === slides.length - 1;
  const isOver = isLast && elapsed >= length;
  const Icon = topicOf(lesson.category)?.icon;

  useEffect(() => {
    if (!isPlaying) return;
    const timer = setInterval(() => setElapsed((value) => value + TICK), TICK);
    return () => clearInterval(timer);
  }, [isPlaying]);

  useEffect(() => {
    // A voice that is still reading is never cut.
    if (!isPlaying || elapsed < length || (hasVoice && speaker()?.speaking)) return;
    if (isLast) {
      setIsPlaying(false);
      onEnd();
    } else {
      setIndex(index + 1);
      setElapsed(0);
    }
  }, [isPlaying, elapsed, length, hasVoice, isLast, index, onEnd]);

  useEffect(() => {
    const voice = speaker();
    const words = slides[index];
    if (!voice || !hasVoice || !isPlaying || !words) return;
    const speech = new SpeechSynthesisUtterance(words);
    speech.lang = "en-GB";
    voice.speak(speech);
    return () => voice.cancel();
  }, [hasVoice, isPlaying, index, slides]);

  const go = (next: number) => {
    setIndex(Math.max(0, Math.min(slides.length - 1, next)));
    setElapsed(0);
  };
  const play = () => {
    if (isOver) go(0);
    setHasStarted(true);
    setIsPlaying(!isPlaying);
  };
  const total = lengths.reduce((sum, value) => sum + value, 0);
  const past = lengths.slice(0, index).reduce((sum, value) => sum + value, 0) + Math.min(elapsed, length);
  return (
    <div className="player" data-guide="player">
      <div className="player-screen">
        {hasStarted ? <p key={index}>{slides[index]}</p> : (
          <button type="button" className="poster" onClick={play} aria-label={`Play: ${lesson.title}`}>
            {Icon && <Icon size={150} strokeWidth={0.9} className="poster-art" aria-hidden="true" />}
            <strong>{lesson.title}</strong>
            <span className="poster-play"><Play size={30} fill="currentColor" /></span>
            <small>No video yet: the text plays as slides, about {Math.ceil(total / 60_000)} min.</small>
          </button>
        )}
      </div>
      <div className="player-bar" aria-hidden="true"><span style={{ width: `${(past / total) * 100}%` }} /></div>
      <div className="player-tools">
        <button type="button" className="ghost icon" aria-label={isPlaying ? "Pause" : isOver ? "Play again" : "Play"} onClick={play}>
          {isPlaying ? <Pause size={18} /> : isOver ? <RotateCcw size={18} /> : <Play size={18} />}
        </button>
        <button type="button" className="ghost icon" aria-label="Previous slide" disabled={index === 0} onClick={() => go(index - 1)}><SkipBack size={18} /></button>
        <button
          type="button" className="ghost icon" data-guide="slide-next" aria-label={isLast ? "Finish" : "Next slide"} disabled={isOver}
          onClick={() => {
            setHasStarted(true);
            if (isLast) {
              setElapsed(length);
              setIsPlaying(false);
              onEnd();
            } else go(index + 1);
          }}
        >
          <SkipForward size={18} />
        </button>
        <span className="number">{index + 1} / {slides.length}</span>
        {speaker() && (
          <button type="button" className="ghost" aria-pressed={hasVoice} onClick={() => setHasVoice(!hasVoice)}>
            {hasVoice ? <Volume2 size={18} /> : <VolumeX size={18} />} Voice {hasVoice ? "on" : "off"}
          </button>
        )}
      </div>
    </div>
  );
}

export function Player({ lesson, onEnd }: { lesson: VideoLesson; onEnd: () => void }) {
  if (!lesson.video_url) return <Slides lesson={lesson} onEnd={onEnd} />;
  const address = embedAddress(lesson.video_url);
  return (
    <div className="player" data-guide="player">
      <div className="player-screen">
        {address
          ? <iframe src={address} title={lesson.title} allow="fullscreen; picture-in-picture" allowFullScreen referrerPolicy="strict-origin-when-cross-origin" />
          : <video src={lesson.video_url} controls onEnded={onEnd} />}
      </div>
    </div>
  );
}
