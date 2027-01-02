use std::io;
use std::net::Ipv4Addr;

use axum::body::{Body, Bytes, to_bytes};
use axum::http::{Request, header};
use hyper::client::conn::http1;
use hyper_util::rt::TokioIo;
use serde::Deserialize;
use thiserror::Error;
use tokio::net::TcpStream;

use crate::failure::Failure;
use crate::kernel_command::KernelCommand;

const REPLY_LIMIT: usize = 1_000_000;

#[derive(Deserialize)]
struct Reply {
    ok: bool,
    message: String,
}

#[derive(Debug, Error)]
enum NoReply {
    #[error(transparent)]
    NotConnected(#[from] io::Error),
    #[error(transparent)]
    Broken(#[from] hyper::Error),
    #[error(transparent)]
    TooLong(#[from] axum::Error),
    #[error(transparent)]
    NotUnderstood(#[from] serde_json::Error),
}

pub async fn give(command: &KernelCommand, port: u16) -> Result<(), Failure> {
    let reply = ask(command, port)
        .await
        .map_err(|no_reply| match no_reply {
            NoReply::NotConnected(_) => Failure::NoMeeting { port },
            error => Failure::NoReply {
                port,
                reason: error.to_string(),
            },
        })?;
    if !reply.ok {
        return Err(Failure::CommandRefused(reply.message));
    }
    println!("{}", reply.message);
    Ok(())
}

async fn ask(command: &KernelCommand, port: u16) -> Result<Reply, NoReply> {
    let body = serde_json::to_vec(command).expect("every command can be written as JSON");
    let reply = post(body, port).await?;
    Ok(serde_json::from_slice(&reply)?)
}

async fn post(body: Vec<u8>, port: u16) -> Result<Bytes, NoReply> {
    let stream = TcpStream::connect((Ipv4Addr::LOCALHOST, port)).await?;
    let (mut sender, connection) = http1::handshake(TokioIo::new(stream)).await?;
    tokio::spawn(connection);
    let request = Request::post("/command")
        .header(header::HOST, format!("{}:{port}", Ipv4Addr::LOCALHOST))
        .body(Body::from(body))
        .expect("the request is well formed");
    let response = sender.send_request(request).await?;
    Ok(to_bytes(Body::new(response.into_body()), REPLY_LIMIT).await?)
}
