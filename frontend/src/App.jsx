/**
 * Open Arena — Frontend App Entry
 *
 * The main OpenArena component is in OpenArena.jsx
 * (same component from the artifact, now connected to real API).
 *
 * To use with real API:
 * 1. Import the api client: import api from './api'
 * 2. Replace simulated responses with api calls
 * 3. Example: const result = await api.chatComplete({...})
 */

import OpenArena from "./OpenArena.jsx";

export default function App() {
  return <OpenArena />;
}
