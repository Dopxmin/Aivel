package com.pvpai.bridge;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.io.PrintWriter;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.util.concurrent.atomic.AtomicReference;

public class SocketClient {
    private final String host;
    private final int port;
    private Socket socket;
    private PrintWriter out;
    private BufferedReader in;
    private volatile boolean connected = false;
    private volatile boolean running = true;

    // Asynchronous state transfer: Zero wait on Minecraft's main client render thread
    private final AtomicReference<String> pendingStateToSend = new AtomicReference<>(null);
    private final AtomicReference<String> latestReceivedAction = new AtomicReference<>(null);

    private Thread workerThread;

    public SocketClient(String host, int port) {
        this.host = host;
        this.port = port;
        startWorker();
    }

    private synchronized void startWorker() {
        if (workerThread != null && workerThread.isAlive()) return;
        workerThread = new Thread(this::runWorker, "PvPAI-AsyncBridge");
        workerThread.setDaemon(true);
        workerThread.setPriority(Thread.NORM_PRIORITY - 1);
        workerThread.start();
    }

    private void runWorker() {
        while (running) {
            if (!connected) {
                tryConnect();
                if (!connected) {
                    try {
                        Thread.sleep(400);
                    } catch (InterruptedException ignored) {}
                    continue;
                }
            }

            try {
                // 1. Check if the Minecraft client tick queued a state update
                String state = pendingStateToSend.getAndSet(null);
                if (state != null && out != null) {
                    out.println(state);
                    if (out.checkError()) {
                        disconnect();
                        continue;
                    }

                    // 2. Read action packet from Python bridge (Blocks ONLY this background thread, NEVER the game!)
                    String action = in.readLine();
                    if (action != null) {
                        latestReceivedAction.set(action);
                    } else {
                        disconnect();
                        continue;
                    }
                } else {
                    // Small yield when idle to avoid CPU spinning
                    Thread.sleep(2);
                }
            } catch (Exception e) {
                disconnect();
            }
        }
    }

    private void tryConnect() {
        try {
            disconnect();
            Socket s = new Socket();
            s.connect(new InetSocketAddress(host, port), 800);
            s.setTcpNoDelay(true);
            s.setSoTimeout(3000); // 3-second background timeout; game runs at full 144+ FPS without waiting
            out = new PrintWriter(s.getOutputStream(), true);
            in = new BufferedReader(new InputStreamReader(s.getInputStream()));
            socket = s;
            connected = true;
            System.out.println("[PvPAI] Async Bridge connected to " + host + ":" + port);
        } catch (Exception ignored) {
            disconnect();
        }
    }

    /**
     * Non-blocking queue of state snapshot from Minecraft main thread.
     * Takes ~0.0001 ms.
     */
    public void queueState(String stateJson) {
        pendingStateToSend.set(stateJson);
    }

    /**
     * Non-blocking retrieval of latest policy action packet.
     * Takes ~0.0001 ms.
     */
    public String getLatestAction() {
        return latestReceivedAction.get();
    }

    public boolean isConnected() {
        return connected;
    }

    public void disconnect() {
        connected = false;
        try {
            if (in != null) in.close();
            if (out != null) out.close();
            if (socket != null) socket.close();
        } catch (Exception ignored) {}
        in = null;
        out = null;
        socket = null;
    }

    public void stop() {
        running = false;
        disconnect();
    }
}
