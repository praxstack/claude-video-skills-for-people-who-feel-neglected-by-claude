import React from 'react';
import {Composition} from 'remotion';
import {Main, TOTAL_F} from './Main';
import {FPS} from './lib';

export const Root: React.FC = () => (
  <Composition id="LC787" component={Main} durationInFrames={TOTAL_F} fps={FPS} width={1920} height={1080} />
);
