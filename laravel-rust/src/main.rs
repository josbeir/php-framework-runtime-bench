use std::process::ExitCode;

use laravel::config::{
    self, Env,
    database::{ConnectionConfig, Database},
};
use laravel::model::{BelongsTo, model};
use laravel::pagination::Paginator;
use laravel::prelude::*;
use laravel::time::Timestamp;

#[model]
pub struct Author {
    pub id: i64,
    pub username: String,
    pub created_at: Timestamp,
    pub updated_at: Timestamp,
}

#[model]
pub struct Chirp {
    pub id: i64,
    pub text: String,
    pub author_id: i64,
    pub created_at: Timestamp,
    pub updated_at: Timestamp,

    #[belongs_to]
    pub author: BelongsTo<Author>,
}

#[config::section]
fn database(env: &Env) -> Database {
    let mut connections = Database::from_env(env);
    connections
        .add_connection(
            "mariadb",
            ConnectionConfig::new("mariadb://benchmark:benchmark@rust-db:3306/benchmark"),
        )
        .apply_env(env);
    connections
}

async fn feed() -> laravel::Result<Json<Paginator<Chirp>>> {
    let page = Chirp::query()
        .with(Chirp::author)
        .order_by(Chirp::id.desc())
        .paginate(50)
        .await?;

    Ok(Json(page))
}

async fn detail(mut chirp: Chirp) -> laravel::Result<Json<Chirp>> {
    chirp.load(Chirp::author).await?;

    Ok(Json(chirp))
}

fn main() -> ExitCode {
    Application::configure()
        .with_routing(|routing, _| {
            routing.api_prefix("/api/v1").api(|routes| {
                routes.get("/chirps", feed);
                routes.get("/chirps/{chirp}", detail);
            });
        })
        .run()
}
