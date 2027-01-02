use std::convert::Infallible;
use std::io;
use std::net::Ipv4Addr;
use std::sync::Arc;
use std::sync::atomic::{AtomicU64, Ordering};

use axum::Router;
use axum::body::Bytes;
use axum::extract::ws::{CloseFrame, Message, WebSocket, close_code};
use axum::extract::{Request, State, WebSocketUpgrade};
use axum::http::{StatusCode, header};
use axum::middleware::{self, Next};
use axum::response::{IntoResponse, Response};
use axum::routing::{get, post};
use axum::serve::ListenerExt;
use tokio::net::TcpListener;
use tokio::sync::mpsc::{Sender, channel, unbounded_channel};
use tokio::sync::oneshot;

use crate::clients::{ClientEvent, ClientId, ToClient};
use crate::event::Event;
use crate::kernel_command::{CommandReply, GivenCommand, KernelCommand};
use crate::websocket_messages::FromKernel;

const CLOSE_REASON_LIMIT: usize = 123;

pub struct Server {
    listener: TcpListener,
}

struct Shared {
    events: Sender<Event>,
    next_client: AtomicU64,
    connected: Sender<Infallible>,
}

struct Mistake(String);

impl Server {
    pub async fn listen(port: u16) -> io::Result<Self> {
        let listener = TcpListener::bind((Ipv4Addr::LOCALHOST, port)).await?;
        Ok(Self { listener })
    }

    pub fn address(&self) -> io::Result<String> {
        Ok(format!("http://{}", self.listener.local_addr()?))
    }

    pub async fn serve(
        self,
        events: Sender<Event>,
        switched_off: impl Future<Output = ()> + Send + 'static,
    ) -> io::Result<()> {
        let (connected, mut last_client) = channel(1);
        let shared = Shared {
            events,
            next_client: AtomicU64::new(1),
            connected,
        };
        let router = Router::new()
            .route("/ws", get(open_websocket))
            .route("/command", post(answer_command))
            .with_state(Arc::new(shared))
            .layer(middleware::from_fn(refuse_browser_pages));
        let listener = self.listener.tap_io(|connection| {
            let _ = connection.set_nodelay(true);
        });
        axum::serve(listener, router)
            .with_graceful_shutdown(switched_off)
            .await?;
        last_client.recv().await;
        Ok(())
    }
}

async fn refuse_browser_pages(request: Request, next: Next) -> Response {
    if request.headers().contains_key(header::ORIGIN) {
        let reason = "Connections from a browser page are refused";
        return (StatusCode::FORBIDDEN, reason).into_response();
    }
    next.run(request).await
}

async fn answer_command(State(shared): State<Arc<Shared>>, body: Bytes) -> Response {
    let command: KernelCommand = match serde_json::from_slice(&body) {
        Ok(command) => command,
        Err(error) => {
            let reply = CommandReply::refused(format!("This command is broken: {error}"));
            return (StatusCode::BAD_REQUEST, json(&reply)).into_response();
        }
    };
    let (reply_to, reply) = oneshot::channel();
    let given = GivenCommand { command, reply_to };
    let _ = shared.events.send(Event::Command(given)).await;
    let reply = reply
        .await
        .unwrap_or_else(|_| CommandReply::refused("The system is being switched off"));
    json(&reply).into_response()
}

fn json(reply: &CommandReply) -> impl IntoResponse {
    let text = serde_json::to_string(reply).expect("every reply can be written as JSON");
    ([(header::CONTENT_TYPE, "application/json")], text)
}

async fn open_websocket(State(shared): State<Arc<Shared>>, upgrade: WebSocketUpgrade) -> Response {
    let id = shared.next_client.fetch_add(1, Ordering::Relaxed);
    let events = shared.events.clone();
    let connected = shared.connected.clone();
    upgrade.on_upgrade(move |mut socket| async move {
        let result = serve_client(&mut socket, id, &events).await;
        report(&events, id, ClientEvent::Gone).await;
        if let Err(Mistake(reason)) = result {
            close(socket, &reason).await;
        }
        drop(connected);
    })
}

async fn serve_client(
    socket: &mut WebSocket,
    id: ClientId,
    events: &Sender<Event>,
) -> Result<(), Mistake> {
    let (outbox, mut outgoing) = unbounded_channel();
    report(events, id, ClientEvent::Connected(outbox)).await;
    loop {
        tokio::select! {
            message = outgoing.recv() => match message {
                Some(ToClient::Message(message)) => {
                    if socket.send(text(&message)).await.is_err() {
                        return Ok(());
                    }
                }
                Some(ToClient::Refusal(reason)) => return Err(Mistake(reason)),
                None => return Ok(()),
            },
            message = socket.recv() => match message {
                Some(Ok(Message::Text(text))) => {
                    let message = serde_json::from_str(&text)
                        .map_err(|error| Mistake(format!("this message is broken: {error}")))?;
                    report(events, id, ClientEvent::Message(message)).await;
                }
                Some(Ok(_)) => {}
                Some(Err(_)) | None => return Ok(()),
            },
        }
    }
}

async fn report(events: &Sender<Event>, id: ClientId, event: ClientEvent) {
    let _ = events.send(Event::Client { id, event }).await;
}

fn text(message: &FromKernel) -> Message {
    let text = serde_json::to_string(message).expect("every message can be written as JSON");
    Message::Text(text.into())
}

async fn close(mut socket: WebSocket, reason: &str) {
    let reason = &reason[..reason.floor_char_boundary(CLOSE_REASON_LIMIT)];
    let frame = CloseFrame {
        code: close_code::POLICY,
        reason: reason.into(),
    };
    let _ = socket.send(Message::Close(Some(frame))).await;
    while let Some(Ok(_)) = socket.recv().await {}
}
