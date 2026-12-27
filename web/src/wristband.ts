import {
  BufferAttribute, BufferGeometry, CanvasTexture, CylinderGeometry, DirectionalLight, DoubleSide, Group,
  LinearFilter, Mesh, MeshBasicMaterial, MeshPhysicalMaterial, NeutralToneMapping, PerspectiveCamera,
  PlaneGeometry, PMREMGenerator, Scene, SRGBColorSpace, WebGLRenderer,
} from "three";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import { bars } from "./ids";

export type Label = { name: string; born: string; ssn: string; address: string };
export type Print = { person: Label; code: Label & { patient: string } };
export type Wristband = { print: (labels: Print) => void; turn: (amount: number) => void; dispose: () => void };

const HALF_WIDTH = 2.3;
const HALF_DEPTH = 1.75;
const HEIGHT = 1.42;
const THICKNESS = 0.035;
const SEGMENTS = 220;
const INK = "#14161b";
const FACE = '"Sofia Sans Extra Condensed Variable"';

/** Builds the band and returns its controls, or null where 3D is not available. */
export async function createWristband(holder: HTMLElement, calm: boolean): Promise<Wristband | null> {
  let renderer: WebGLRenderer;
  try {
    renderer = new WebGLRenderer({ antialias: true, alpha: true });
  } catch {
    return null;
  }
  // The label is drawn as a picture, so its typeface has to be ready first.
  await Promise.all([document.fonts.load(`750 40px ${FACE}`), document.fonts.load('500 20px "Sofia Sans Variable"')]);

  renderer.toneMapping = NeutralToneMapping;
  renderer.toneMappingExposure = 1.08;
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  holder.append(renderer.domElement);

  const scene = new Scene();
  const environment = new PMREMGenerator(renderer).fromScene(new RoomEnvironment(), 0.03).texture;
  scene.environment = environment;
  scene.environmentIntensity = 0.72;
  const lamp = new DirectionalLight("#ffffff", 1.7);
  lamp.position.set(-3.5, 4, 6);
  scene.add(lamp);

  const canvas = document.createElement("canvas");
  canvas.width = Math.min(innerWidth < 768 ? 4096 : 8192, renderer.capabilities.maxTextureSize);
  canvas.height = Math.round(canvas.width * 0.108);
  const texture = new CanvasTexture(canvas);
  texture.colorSpace = SRGBColorSpace;
  texture.anisotropy = renderer.capabilities.getMaxAnisotropy();
  texture.generateMipmaps = false;
  texture.minFilter = LinearFilter;

  const holes = new CanvasTexture(punch());
  const plastic = { roughness: 0.38, clearcoat: 0.5, clearcoatRoughness: 0.28, side: DoubleSide } as const;
  const top = HEIGHT / 2;
  const printed = new MeshPhysicalMaterial({ ...plastic, map: texture, alphaMap: holes, alphaTest: 0.5 });
  const plain = new MeshPhysicalMaterial({ ...plastic, color: "#f1f2f4", roughness: 0.6 });
  const holesOnly = new MeshPhysicalMaterial({ ...plastic, color: "#dfe2e8", roughness: 0.7, alphaMap: holes, alphaTest: 0.5 });
  const band = new Group();
  band.add(
    new Mesh(strip([0, -top], [0, top]), printed),
    new Mesh(strip([-THICKNESS, -top], [-THICKNESS, top]), holesOnly),
    new Mesh(strip([-THICKNESS, top], [0, top]), plain),
    new Mesh(strip([-THICKNESS, -top], [0, -top]), plain),
  );
  const snap = new Mesh(new CylinderGeometry(0.2, 0.23, 0.09, 40), plain);
  snap.rotation.z = Math.PI / 2;
  snap.position.set(-HALF_WIDTH - 0.045, slack(0), 0);
  band.add(snap);

  const tilt = new Group();
  tilt.add(band);
  tilt.rotation.z = -0.055;
  const shadow = contactShadow();
  const everything = new Group();
  everything.add(tilt, shadow);
  scene.add(everything);

  const camera = new PerspectiveCamera(26, 1, 0.1, 60);
  let target = 0;
  let shown = 0;
  let pull = 0;
  let dragFrom: number | null = null;
  let frame = 0;
  let visible = true;

  const place = () => {
    const { clientWidth: width, clientHeight: height } = holder;
    if (!width || !height) return;
    renderer.setSize(width, height);
    // On wide screens the band shares the page with the words, so it keeps to the right of them.
    // Otherwise it has its own row and fills it.
    const beside = matchMedia("(width >= 80rem)").matches;
    const pixelsPerUnit = beside ? Math.min(width / 7.2, height * 0.255) : Math.min(width / 5.1, height / 3);
    camera.aspect = width / height;
    const distance = height / pixelsPerUnit / 2 / Math.tan((camera.fov * Math.PI) / 360);
    camera.position.set(0, distance * 0.17, distance);
    camera.lookAt(0, 0, 0);
    camera.updateProjectionMatrix();
    everything.position.set(beside ? (0.17 * width) / pixelsPerUnit : 0, beside ? (-0.135 * height) / pixelsPerUnit : 0.12, 0);
    request();
  };

  const draw = () => {
    frame = 0;
    // The picture eases towards the scroll position. The scroll itself is never touched.
    shown += calm ? target - shown : (target - shown) * 0.16;
    if (dragFrom === null) pull *= 0.88;
    band.rotation.y = -0.08 + shown * (Math.PI + 0.2) + pull;
    renderer.render(scene, camera);
    if (Math.abs(target - shown) > 0.0004 || (dragFrom === null && Math.abs(pull) > 0.001)) request();
  };
  const request = () => { if (visible) frame ||= requestAnimationFrame(draw); };

  const surface = renderer.domElement;
  const start = (e: PointerEvent) => { dragFrom = e.clientX - pull * 260; surface.setPointerCapture(e.pointerId); };
  const move = (e: PointerEvent) => { if (dragFrom !== null) { pull = (e.clientX - dragFrom) / 260; request(); } };
  const release = () => { dragFrom = null; request(); };
  surface.addEventListener("pointerdown", start);
  surface.addEventListener("pointermove", move);
  surface.addEventListener("pointerup", release);
  surface.addEventListener("pointercancel", release);

  const resized = new ResizeObserver(place);
  resized.observe(holder);
  const seen = new IntersectionObserver(([entry]) => { visible = entry.isIntersecting; request(); });
  seen.observe(holder);
  place();

  return {
    print(labels) {
      paint(canvas, labels);
      texture.needsUpdate = true;
      request();
    },
    turn(amount) {
      target = amount;
      request();
    },
    dispose() {
      cancelAnimationFrame(frame);
      resized.disconnect();
      seen.disconnect();
      scene.traverse((part) => {
        if (part instanceof Mesh) { part.geometry.dispose(); part.material.dispose(); }
      });
      texture.dispose();
      holes.dispose();
      environment.dispose();
      renderer.dispose();
      surface.remove();
    },
  };
}

/** A worn band is never perfectly level. */
const slack = (angle: number) => 0.05 * Math.sin(angle * 2 + 0.8);

/** A surface between two closed curves. Each curve is [distance outwards, height]. */
function strip(from: [number, number], to: [number, number]): BufferGeometry {
  const positions: number[] = [];
  const normals: number[] = [];
  const uvs: number[] = [];
  const faces: number[] = [];
  const flat = from[1] === to[1];
  for (let i = 0; i <= SEGMENTS; i++) {
    const angle = (i / SEGMENTS) * Math.PI * 2;
    const x = -HALF_WIDTH * Math.cos(angle);
    const z = HALF_DEPTH * Math.sin(angle);
    const length = Math.hypot(x / HALF_WIDTH ** 2, z / HALF_DEPTH ** 2);
    const nx = x / HALF_WIDTH ** 2 / length;
    const nz = z / HALF_DEPTH ** 2 / length;
    for (const [j, [out, y]] of [from, to].entries()) {
      positions.push(x + nx * out, y + slack(angle), z + nz * out);
      normals.push(...(flat ? [0, Math.sign(from[1]), 0] : [nx, 0, nz]));
      uvs.push(i / SEGMENTS, j);
    }
    if (i < SEGMENTS) faces.push(i * 2, i * 2 + 2, i * 2 + 1, i * 2 + 1, i * 2 + 2, i * 2 + 3);
  }
  const shape = new BufferGeometry();
  shape.setAttribute("position", new BufferAttribute(new Float32Array(positions), 3));
  shape.setAttribute("normal", new BufferAttribute(new Float32Array(normals), 3));
  shape.setAttribute("uv", new BufferAttribute(new Float32Array(uvs), 2));
  shape.setIndex(faces);
  return shape;
}

function contactShadow(): Mesh {
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = 256;
  const pen = canvas.getContext("2d")!;
  const fade = pen.createRadialGradient(128, 128, 50, 128, 128, 128);
  fade.addColorStop(0, "rgba(70,45,0,.42)");
  fade.addColorStop(0.55, "rgba(70,45,0,.2)");
  fade.addColorStop(1, "rgba(70,45,0,0)");
  pen.fillStyle = fade;
  pen.fillRect(0, 0, 256, 256);
  const shadow = new Mesh(
    new PlaneGeometry(HALF_WIDTH * 2.9, HALF_DEPTH * 2.9),
    new MeshBasicMaterial({ map: new CanvasTexture(canvas), transparent: true, depthWrite: false }),
  );
  shadow.rotation.x = -Math.PI / 2;
  shadow.position.y = -HEIGHT / 2 - 0.12;
  return shadow;
}

/** Prints the person on one side of the band and their made-up codes on the other. */
function paint(canvas: HTMLCanvasElement, { person, code }: Print) {
  const pen = canvas.getContext("2d")!;
  const { width, height } = canvas;
  pen.fillStyle = "#ffffff";
  pen.fillRect(0, 0, width, height);
  pen.fillStyle = INK;
  pen.textBaseline = "alphabetic";

  const labelWidth = width * 0.27;
  const type = (size: number) => `750 ${height * size}px ${FACE}`;
  const details = (left: number, label: Label) => {
    const columns: [string, string, number][] = [
      ["Born", label.born, 0], ["Social security", label.ssn, 0.33], ["Address", label.address, 0.67],
    ];
    for (const [title, value, at] of columns) {
      pen.font = `500 ${height * 0.075}px "Sofia Sans Variable"`;
      pen.fillText(title, left + labelWidth * at, height * 0.7);
      pen.font = type(0.17);
      pen.fillText(value, left + labelWidth * at, height * 0.86);
    }
  };

  const front = width * 0.25 - labelWidth / 2;
  let size = 0.44;
  pen.font = type(size);
  const needed = pen.measureText(person.name).width;
  if (needed > labelWidth) pen.font = type((size *= labelWidth / needed));
  pen.fillText(person.name, front, height * 0.5);
  details(front, person);

  const back = width * 0.75 - labelWidth / 2;
  const marks = bars(code.patient);
  const last = marks.at(-1)!;
  const unit = labelWidth / (last.x + last.width);
  for (const bar of marks) pen.fillRect(back + bar.x * unit, height * 0.12, bar.width * unit, height * 0.3);
  pen.font = type(0.115);
  pen.fillText(code.patient, back, height * 0.54);
  details(back, code);
}

/** Marks where the plastic is cut away, so the page shows through the holes. */
function punch(): HTMLCanvasElement {
  const canvas = document.createElement("canvas");
  canvas.width = 4096;
  canvas.height = 442;
  const { width, height } = canvas;
  const pen = canvas.getContext("2d")!;
  pen.fillStyle = "#fff";
  pen.fillRect(0, 0, width, height);
  pen.fillStyle = "#000";
  for (const middle of [0.5, 0.94]) {
    for (let i = -2; i <= 2; i++) {
      pen.beginPath();
      pen.arc(width * (middle + i * 0.0165), height / 2, height * 0.062, 0, Math.PI * 2);
      pen.fill();
    }
  }
  return canvas;
}
