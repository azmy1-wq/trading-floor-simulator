import { Pause, Play, Volume2, VolumeX } from "lucide-react";
import { useRef, useState } from "react";
import { Link } from "react-router";
import "../../styles/promo.css";

const matches = (query: string) => window.matchMedia?.(query).matches ?? false;

/** The short film of the platform. It starts without sound, because browsers refuse to start it otherwise. */
export function PromoVideo() {
  const video = useRef<HTMLVideoElement>(null);
  const [isMuted, setIsMuted] = useState(true);
  const [isPlaying, setIsPlaying] = useState(false);
  // The panel is hidden on small screens: the film is not downloaded there.
  const [isShown] = useState(() => !matches("(max-width: 60rem)"));
  const [isCalm] = useState(() => matches("(prefers-reduced-motion: reduce)"));
  if (!isShown) return null;

  const play = () => void video.current?.play().catch(() => undefined);
  const toggleSound = () => {
    const film = video.current;
    if (!film) return;
    // With the sound, the film is told from its beginning.
    if (isMuted) {
      film.currentTime = 0;
      play();
    }
    setIsMuted(!isMuted);
  };
  return (
    <figure className="promo">
      <video
        ref={video} aria-label="Film of the platform, 46 seconds" poster="/promo/promo.jpg" width={1280} height={720}
        autoPlay={!isCalm} muted={isMuted} loop playsInline preload="metadata"
        onPlay={() => setIsPlaying(true)} onPause={() => setIsPlaying(false)}
      >
        <source src="/promo/promo.webm" type="video/webm" />
        <source src="/promo/promo.mp4" type="video/mp4" />
      </video>
      <figcaption>
        <button type="button" className="secondary" onClick={() => (isPlaying ? video.current?.pause() : play())}>
          {isPlaying ? <Pause size={16} /> : <Play size={16} />} {isPlaying ? "Pause" : "Play"}
        </button>
        <button type="button" className="secondary" onClick={toggleSound}>
          {isMuted ? <Volume2 size={16} /> : <VolumeX size={16} />} {isMuted ? "Turn the sound on" : "Turn the sound off"}
        </button>
        <Link to="/explore">Explore the markets</Link>
      </figcaption>
    </figure>
  );
}
