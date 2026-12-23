mod app;
mod font;
mod notification;

use app::SoukouApp;
use gpui::{
    App, AppContext, Bounds, Focusable, WindowBounds, WindowDecorations, WindowOptions, actions,
    px, size,
};
use menu::{OpenSettings, Quit};
use settings::open_settings_window;
use std::path::PathBuf;

const APP_ID: &str = "dev.monj.soukou";
const MAIN_WINDOW_WIDTH: f32 = 1200.0;
const MAIN_WINDOW_HEIGHT: f32 = 800.0;

actions!(
    soukou,
    [
        DismissActiveModal,
        OpenModalPrimary,
        ConfirmEpubMeta,
        DismissEpubMetaForm,
        OpenFilePicker,
        DismissFilePicker,
        ConfirmFilePicker,
        FilePickerSelectNext,
        FilePickerSelectPrevious,
        OpenCommandPalette,
        DismissCommandPalette,
        ConfirmCommandPalette,
        CommandPaletteSelectNext,
        CommandPaletteSelectPrevious,
    ]
);

#[derive(Clone, Debug, PartialEq, Eq, gpui::Action)]
#[action(namespace = soukou, no_json, no_register)]
pub(crate) struct OpenFilePickerPath {
    path: PathBuf,
}

#[derive(Clone, Debug, PartialEq, Eq, gpui::Action)]
#[action(namespace = soukou, no_json, no_register)]
pub(crate) struct ExecuteCommandPaletteCommand {
    command_id: usize,
}

fn main() {
    if std::env::var("SOUKOU_DEVELOPMENT_MODE").is_ok() {
        let _ = dotenvy::dotenv();
    }

    let application = gpui_platform::application();

    application.run(move |cx: &mut App| {
        font::init(cx);
        theme::init(cx);
        settings::init(cx);
        workspace::WorkspaceState::init(cx);
        editor::init(cx);
        menu::init(cx);
        ui::init(cx);

        cx.on_action(|_: &Quit, cx| cx.quit());

        let main_window = cx.open_window(
            title_bar::configure_window_options(WindowOptions {
                window_bounds: Some(WindowBounds::Windowed(Bounds::centered(
                    None,
                    size(px(MAIN_WINDOW_WIDTH), px(MAIN_WINDOW_HEIGHT)),
                    cx,
                ))),
                app_id: Some(APP_ID.into()),
                is_movable: true,
                is_resizable: true,
                window_decorations: Some(WindowDecorations::Client),
                ..Default::default()
            }),
            move |_, cx| cx.new(SoukouApp::new),
        );

        cx.spawn(async move |cx| {
            let main_window = match main_window.await {
                Ok(window) => window,
                Err(error) => {
                    eprintln!("メインウィンドウを開けませんでした: {error}");
                    cx.update(|cx| cx.quit());
                    return;
                }
            };
            cx.update(|cx| {
                if let Err(error) = main_window.update(cx, |view, window, cx| {
                    window.focus(&view.focus_handle(cx), cx);
                    cx.activate(true);
                }) {
                    eprintln!("メインウィンドウを表示できませんでした: {error}");
                    cx.quit();
                    return;
                }
                cx.on_action(move |_: &OpenSettings, cx| {
                    let settings_window = open_settings_window(cx);
                    cx.spawn(async move |cx| {
                        if let Err(error) = settings_window.await {
                            let detail = error.to_string();
                            if let Err(error) = main_window.update(cx, |view, _, cx| {
                                view.show_error_modal("設定画面を開けませんでした", detail, cx);
                            }) {
                                eprintln!("設定画面のエラーを表示できませんでした: {error}");
                            }
                        }
                    })
                    .detach();
                });
            });
        })
        .detach();
    })
}
