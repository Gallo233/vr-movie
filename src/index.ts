import * as xb from 'xrblocks';
import {SpaceOdysseyScene} from './SpaceOdysseyScene.ts';

document.addEventListener('DOMContentLoaded', () => {
  const options = new xb.Options();
  options.setAppTitle('星际漫游 180° · Cosmic Odyssey XR');
  options.setAppDescription(
    '近在咫尺的巨型离心空间站、壮丽环状行星与引力透镜黑洞——致敬《2001太空漫游》《星际穿越》《挽救计划》',
  );
  options.xrButton.showEnterSimulatorButton = true;
  options.reticles.enabled = true;

  xb.add(new SpaceOdysseyScene());
  void xb.init(options);
});
