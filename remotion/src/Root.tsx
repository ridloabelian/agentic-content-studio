import React from "react";
import { Composition } from "remotion";
import { AgenticPlaybookVideo } from "./AgenticPlaybookVideo";
import timelineData from "../../episodes/ep02-p46/timeline.json";

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition
        id="AgenticPlaybook9x16"
        component={AgenticPlaybookVideo}
        durationInFrames={timelineData.total_frames || 1100}
        fps={timelineData.fps || 30}
        width={1080}
        height={1920}
        defaultProps={{
          timeline: timelineData,
        }}
      />
    </>
  );
};
