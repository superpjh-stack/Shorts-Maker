"use client";

import { useRef, useState } from "react";
import { Play, Pause, Volume2, VolumeX, Maximize2, VideoOff } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Separator } from "@/components/ui/separator";
import { formatDuration } from "@/lib/utils";

interface VideoPreviewProps {
  videoUrl: string;
  metadata: {
    duration: number;
    resolution: string;
    clipCount: number;
  };
}

export function VideoPreview({ videoUrl, metadata }: VideoPreviewProps) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const [playing, setPlaying] = useState(false);
  const [muted, setMuted] = useState(false);
  const [currentTime, setCurrentTime] = useState(0);
  const [videoError, setVideoError] = useState(false);

  const togglePlay = () => {
    const el = videoRef.current;
    if (!el) return;
    if (playing) {
      el.pause();
    } else {
      void el.play();
    }
    setPlaying(!playing);
  };

  const toggleMute = () => {
    const el = videoRef.current;
    if (!el) return;
    el.muted = !muted;
    setMuted(!muted);
  };

  const handleFullscreen = () => {
    const el = videoRef.current;
    if (!el) return;
    void el.requestFullscreen?.();
  };

  const handleTimeUpdate = () => {
    if (videoRef.current) {
      setCurrentTime(Math.floor(videoRef.current.currentTime));
    }
  };

  const handleSeek = (e: React.ChangeEvent<HTMLInputElement>) => {
    const el = videoRef.current;
    if (!el) return;
    const t = parseFloat(e.target.value);
    el.currentTime = t;
    setCurrentTime(Math.floor(t));
  };

  if (videoError) {
    return (
      <div className="rounded-xl border overflow-hidden bg-black">
        <div className="aspect-[9/16] max-h-[480px] flex flex-col items-center justify-center gap-3 text-white/60 px-6 text-center">
          <VideoOff className="h-12 w-12 text-white/30" />
          <p className="text-sm font-medium text-white/70">영상을 불러올 수 없습니다</p>
          <p className="text-xs text-white/40">
            시뮬레이션 모드에서는 실제 영상이 생성되지 않습니다.
            <br />
            실제 환경에서는 FFmpeg으로 편집된 MP4 파일이 표시됩니다.
          </p>
        </div>
        <div className="bg-muted/30 px-4 py-2.5 flex items-center gap-4 text-xs text-muted-foreground">
          <span>총 길이: {formatDuration(metadata.duration)}</span>
          <Separator orientation="vertical" className="h-3" />
          <span>해상도: {metadata.resolution}</span>
          <Separator orientation="vertical" className="h-3" />
          <span>포함 클립: {metadata.clipCount}개</span>
        </div>
      </div>
    );
  }

  return (
    <div className="rounded-xl border overflow-hidden bg-black">
      {/* 영상 플레이어 */}
      <div className="relative aspect-[9/16] max-h-[480px] bg-black flex items-center justify-center">
        <video
          ref={videoRef}
          src={videoUrl}
          className="h-full w-auto max-w-full"
          onTimeUpdate={handleTimeUpdate}
          onEnded={() => setPlaying(false)}
          onError={() => setVideoError(true)}
        />
        {/* 클릭으로 재생/정지 */}
        <button
          onClick={togglePlay}
          className="absolute inset-0 flex items-center justify-center"
          aria-label={playing ? "일시정지" : "재생"}
        >
          {!playing && (
            <div className="rounded-full bg-black/50 p-4">
              <Play className="h-8 w-8 text-white fill-white" />
            </div>
          )}
        </button>
      </div>

      {/* 컨트롤 바 */}
      <div className="bg-zinc-900 px-4 py-2 space-y-2">
        <input
          type="range"
          min={0}
          max={metadata.duration}
          value={currentTime}
          onChange={handleSeek}
          className="w-full h-1 accent-white cursor-pointer"
        />
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Button
              variant="ghost"
              size="icon"
              className="h-7 w-7 text-white hover:bg-white/10"
              onClick={togglePlay}
            >
              {playing ? (
                <Pause className="h-4 w-4" />
              ) : (
                <Play className="h-4 w-4" />
              )}
            </Button>
            <Button
              variant="ghost"
              size="icon"
              className="h-7 w-7 text-white hover:bg-white/10"
              onClick={toggleMute}
            >
              {muted ? (
                <VolumeX className="h-4 w-4" />
              ) : (
                <Volume2 className="h-4 w-4" />
              )}
            </Button>
            <span className="text-xs text-white/70 font-mono">
              {formatDuration(currentTime)} / {formatDuration(metadata.duration)}
            </span>
          </div>
          <Button
            variant="ghost"
            size="icon"
            className="h-7 w-7 text-white hover:bg-white/10"
            onClick={handleFullscreen}
          >
            <Maximize2 className="h-4 w-4" />
          </Button>
        </div>
      </div>

      {/* 메타 정보 */}
      <div className="bg-muted/30 px-4 py-2.5 flex items-center gap-4 text-xs text-muted-foreground">
        <span>총 길이: {formatDuration(metadata.duration)}</span>
        <Separator orientation="vertical" className="h-3" />
        <span>해상도: {metadata.resolution}</span>
        <Separator orientation="vertical" className="h-3" />
        <span>포함 클립: {metadata.clipCount}개</span>
      </div>
    </div>
  );
}
