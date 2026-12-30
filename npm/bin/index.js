#!/usr/bin/env node
/**
 * Panchangam MCP Server NPX Bridge
 * Spawns the Python package via uvx with full stdio passthrough for MCP hosts.
 */
const { spawn } = require('child_process');

const args = ['--from', 'panchangam', 'panchangam', ...process.argv.slice(2)];

const child = spawn('uvx', args, {
  stdio: 'inherit',
  shell: process.platform === 'win32',
});

child.on('error', (err) => {
  if (err.code === 'ENOENT') {
    console.error('[panchangam Error] "uvx" command not found.');
    console.error('Install uv (https://astral.sh/uv) or run: pip install panchangam');
  } else {
    console.error('[panchangam Error] Failed to start server:', err.message);
  }
  process.exit(1);
});

child.on('close', (code) => {
  process.exit(code || 0);
});
