/** The bell in three dimensions. Loaded apart from the rest, because the library is large. */
import {
  ACESFilmicToneMapping, CylinderGeometry, DirectionalLight, Group, LatheGeometry, Mesh, MeshStandardMaterial,
  PerspectiveCamera, PMREMGenerator, PointLight, Scene, SphereGeometry, SplineCurve, TorusGeometry, Vector2, WebGLRenderer,
} from "three";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import { CLAPPER_SPEED } from "./sound";

export interface BellScene {
  ring: () => void;
  /** Where the pointer is, from -1 to 1. The bell turns slightly towards it. */
  look: (x: number, y: number) => void;
  dispose: () => void;
}

/** Half of the outline of the bell, from the crown to the lip and back inside: [radius, height]. */
const OUTLINE = [
  [0, 1.02], [0.16, 1.02], [0.34, 0.98], [0.47, 0.88], [0.53, 0.72], [0.56, 0.45], [0.6, 0.12], [0.67, -0.2],
  [0.79, -0.5], [0.95, -0.72], [1.06, -0.82], [1.08, -0.9], [1.03, -0.95], [0.96, -0.9], [0.84, -0.7], [0.7, -0.42],
  [0.6, -0.1], [0.52, 0.4], [0.46, 0.76], [0, 0.9],
] as const;

export function createBell(canvas: HTMLCanvasElement, isCalm: boolean): BellScene {
  const renderer = new WebGLRenderer({ canvas, alpha: true, antialias: true });
  renderer.toneMapping = ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.05;
  const scene = new Scene();
  const generator = new PMREMGenerator(renderer);
  const surroundings = generator.fromScene(new RoomEnvironment(), 0.03);
  scene.environment = surroundings.texture;
  scene.environmentIntensity = 0.55;
  const camera = new PerspectiveCamera(32, 1, 0.1, 30);
  camera.position.set(0, 0.12, 5.5);

  const brass = new MeshStandardMaterial({ color: 0xf2a71b, metalness: 1, roughness: 0.24 });
  const worn = new MeshStandardMaterial({ color: 0xb87410, metalness: 1, roughness: 0.42 });
  const steel = new MeshStandardMaterial({ color: 0x4a505a, metalness: 0.9, roughness: 0.38 });

  const all = new Group();
  const swing = new Group();
  swing.position.y = 1.32;
  const add = (parent: Group, geometry: Mesh["geometry"], material: MeshStandardMaterial, y = 0) => {
    const mesh = new Mesh(geometry, material);
    mesh.position.y = y;
    parent.add(mesh);
    return mesh;
  };
  // From the inside to the crown: this order turns the faces outwards.
  const outline = new SplineCurve(OUTLINE.toReversed().map(([radius, height]) => new Vector2(radius, height)))
    .getPoints(90).map(({ x, y }) => new Vector2(Math.max(0, x), y));
  add(swing, new LatheGeometry(outline, 96), brass, -1.32);
  for (const [radius, height] of [[0.572, 0.36], [0.585, 0.26], [0.86, -0.6]] as const) {
    add(swing, new TorusGeometry(radius, 0.018, 12, 96), worn, height - 1.32).rotation.x = Math.PI / 2;
  }
  add(swing, new TorusGeometry(0.13, 0.045, 16, 48), worn, -0.18);
  const clapper = new Group();
  clapper.position.y = -0.6;
  add(clapper, new CylinderGeometry(0.03, 0.03, 1.15, 16), steel, -0.55);
  add(clapper, new SphereGeometry(0.17, 32, 24), steel, -1.16);
  swing.add(clapper);
  all.add(swing);
  const beam = add(all, new CylinderGeometry(0.075, 0.075, 2.7, 32), steel, 1.32);
  beam.rotation.z = Math.PI / 2;
  for (const side of [-1, 1]) {
    const cap = add(all, new SphereGeometry(0.125, 32, 24), brass, 1.32);
    cap.position.x = side * 1.36;
  }
  all.position.y = -0.12;
  scene.add(all);

  const key = new DirectionalLight(0xffe2b0, 2.6);
  key.position.set(-3, 4, 4);
  const rim = new PointLight(0x00c087, 10, 12);
  rim.position.set(3, -0.6, 1.6);
  scene.add(key, rim);

  let turn = { x: 0, y: 0 };
  let rungAt: number | null = null;
  let frame = 0;
  const draw = (now: number) => {
    const seconds = now / 1000;
    const since = rungAt === null ? 60 : seconds - rungAt;
    // At rest it breathes. When struck it swings, and the swing dies out.
    const rest = isCalm ? 0 : Math.sin(seconds * 0.9) * 0.025;
    const force = since < 6 ? Math.exp(-Math.max(0, since - 1.2) * 1.3) : 0;
    swing.rotation.z = rest + force * Math.sin(since * 9) * (isCalm ? 0.04 : 0.2);
    clapper.rotation.z = -force * Math.sin(since * CLAPPER_SPEED) * 0.34;
    all.rotation.y += (turn.x * 0.4 - all.rotation.y) * 0.06;
    all.rotation.x += (turn.y * 0.14 + 0.06 - all.rotation.x) * 0.06;
    renderer.render(scene, camera);
    frame = requestAnimationFrame(draw);
  };
  const resize = () => {
    const { clientWidth: width, clientHeight: height } = canvas;
    if (width === 0 || height === 0) return;
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.setSize(width, height, false);
    camera.aspect = width / height;
    camera.updateProjectionMatrix();
  };
  const observer = new ResizeObserver(resize);
  observer.observe(canvas);
  resize();
  frame = requestAnimationFrame(draw);

  return {
    ring: () => { rungAt = performance.now() / 1000; },
    look: (x, y) => { turn = { x, y }; },
    dispose: () => {
      cancelAnimationFrame(frame);
      observer.disconnect();
      scene.traverse((item) => { if (item instanceof Mesh) (item as Mesh).geometry.dispose(); });
      for (const material of [brass, worn, steel]) material.dispose();
      surroundings.dispose();
      generator.dispose();
      renderer.dispose();
    },
  };
}
