# -*- coding: utf-8 -*-
"""Saved AI model option selection helpers."""

from __future__ import annotations

from shuying_app.features.settings import ai_dialog_model_config as config


class AISettingsDialogModelSelectionMixin:
    def is_default_gpt_dialogue_model(self, model):
        normalized = str(model or "").strip().lower()
        return "gpt" in normalized or "chatgpt" in normalized

    def get_default_dialogue_model_choice(self, options=None, provider=None, saved_model=None):
        provider = provider or self.get_active_ai_provider_settings()
        options = [
            item
            for item in config.split_internal_model_options(options or self.get_saved_ai_model_options())
            if config.is_real_ai_model_option(item)
        ]
        saved_model = str(saved_model if saved_model is not None else self.get_saved_ai_model() or "").strip()
        if saved_model in options:
            return saved_model
        preferred = []
        for option in options:
            if self.is_default_gpt_dialogue_model(option):
                preferred.append(option)
        if preferred:
            return sorted(
                preferred,
                key=lambda option: (-self.score_ai_model_ui_recency(option), options.index(option)),
            )[0]
        if saved_model in options:
            return saved_model
        return options[0] if options else config.DIALOGUE_MODEL_PLACEHOLDER

    def get_saved_ai_model_options(self):
        settings = config.normalize_ai_api_settings(self.ai_api_settings)
        providers = settings.get("providers", {})
        active_key = settings.get("active_provider", "aggregator")
        provider = providers.get(active_key, providers.get("aggregator", {}))
        options = [
            item
            for item in config.split_internal_model_options(provider.get("model_options", []))
            if config.is_real_ai_model_option(item)
        ]
        if provider.get("hide_model_from_ui") and not options:
            return [config.DIALOGUE_MODEL_PLACEHOLDER]
        saved_model = str(provider.get("model", "") or "").strip()
        if config.is_real_ai_model_option(saved_model) and saved_model not in options:
            options.insert(0, saved_model)
        return options

    def get_dialogue_model_options(self):
        options = self.get_saved_ai_model_options()
        if not options:
            return [config.DIALOGUE_MODEL_PLACEHOLDER]
        provider = self.get_active_ai_provider_settings()
        selected_var = getattr(self, "dialogue_model_var", None)
        selected_model = selected_var.get().strip() if hasattr(selected_var, "get") else ""
        default_model = self.get_default_dialogue_model_choice(
            options,
            provider=provider,
            saved_model=str((provider or {}).get("model", "") or "").strip(),
        )
        visible_options = self.compact_video_copywriting_ui_model_options(
            options,
            preferred=(
                selected_model,
                default_model,
                str((provider or {}).get("model", "") or "").strip(),
            ),
        )
        return [config.DIALOGUE_MODEL_PLACEHOLDER, *visible_options]

    def get_saved_ai_vision_model_options(self):
        settings = config.normalize_ai_api_settings(self.ai_api_settings)
        providers = settings.get("providers", {})
        active_key = settings.get("active_provider", "aggregator")
        provider = providers.get(active_key, providers.get("aggregator", {}))
        available_options = self.get_saved_ai_model_options()
        explicit_options = [
            item
            for item in config.split_internal_model_options(provider.get("vision_model_options", []))
            if config.is_video_copywriting_vision_model(item)
        ]
        discovered_options = config.filter_video_copywriting_vision_models(available_options)
        options = []
        for item in [*explicit_options, *discovered_options]:
            if item not in options:
                options.append(item)
        saved_model = str(provider.get("model", "") or "").strip()
        if config.is_video_copywriting_vision_model(saved_model) and saved_model not in options:
            options.insert(0, saved_model)
        saved_vision_model = str(provider.get("vision_model", "") or "").strip()
        if config.is_video_copywriting_vision_model(saved_vision_model) and saved_vision_model not in options:
            options.insert(0, saved_vision_model)
        return options

    def get_video_copywriting_model_options(self):
        options = self.get_saved_ai_vision_model_options()
        if not options:
            return [config.VIDEO_COPYWRITING_VISION_MODEL_PLACEHOLDER]
        provider = self.get_active_ai_provider_settings()
        selected_var = getattr(self, "video_copywriting_model_var", None)
        selected_model = selected_var.get().strip() if hasattr(selected_var, "get") else ""
        saved_vision_model = self.get_video_copywriting_saved_ai_model()
        jiying_default_model = self.get_video_copywriting_jiying_default_vision_model(options)
        visible_options = self.compact_video_copywriting_ui_model_options(
            options,
            preferred=(
                selected_model,
                saved_vision_model,
                jiying_default_model,
                str((provider or {}).get("model", "") or "").strip(),
            ),
        )
        return [config.VIDEO_COPYWRITING_AUTO_FAST_MODEL, *visible_options]

    def get_video_copywriting_saved_ai_model(self):
        settings = config.normalize_ai_api_settings(self.ai_api_settings)
        providers = settings.get("providers", {})
        active_key = settings.get("active_provider", "aggregator")
        provider = providers.get(active_key, providers.get("aggregator", {}))
        vision_options = self.get_saved_ai_vision_model_options()
        vision_model = str((provider or {}).get("vision_model", "") or "").strip()
        if vision_model and config.is_video_copywriting_auto_fast_model(vision_model):
            return config.VIDEO_COPYWRITING_AUTO_FAST_MODEL
        if vision_model in vision_options:
            return vision_model
        return ""

    def get_video_copywriting_jiying_default_vision_model(self, vision_options=None):
        options = config.split_internal_model_options(vision_options or self.get_saved_ai_vision_model_options())
        normalized_options = {str(option or "").strip().lower(): option for option in options}
        if isinstance(config.VIDEO_COPYWRITING_JIYING_DEFAULT_VISION_MODELS, (list, tuple, set)):
            candidates = config.VIDEO_COPYWRITING_JIYING_DEFAULT_VISION_MODELS
        else:
            candidates = config.split_internal_model_options(config.VIDEO_COPYWRITING_JIYING_DEFAULT_VISION_MODELS)
        for candidate in candidates:
            model = normalized_options.get(str(candidate or "").strip().lower())
            if model:
                return model
        return ""

    def get_video_copywriting_default_selected_model(self, video_options=None):
        options = config.split_internal_model_options(video_options or self.get_video_copywriting_model_options())
        vision_options = [item for item in options if item != config.VIDEO_COPYWRITING_AUTO_FAST_MODEL]
        saved_model = self.get_video_copywriting_saved_ai_model()
        if saved_model and config.is_video_copywriting_auto_fast_model(saved_model):
            return config.VIDEO_COPYWRITING_AUTO_FAST_MODEL
        if saved_model in vision_options:
            return saved_model
        return self.get_video_copywriting_jiying_default_vision_model(vision_options) or (options[0] if options else "")

    def resolve_video_copywriting_runtime_model(self, selected_model=None, provider=None):
        vision_options = self.get_saved_ai_vision_model_options()
        model = str(selected_model or "").strip()
        if config.is_video_copywriting_auto_fast_model(model):
            return config.choose_fastest_video_copywriting_vision_model(vision_options)
        if model in vision_options:
            return model
        saved_model = self.get_video_copywriting_saved_ai_model()
        if saved_model and config.is_video_copywriting_auto_fast_model(saved_model):
            return config.choose_fastest_video_copywriting_vision_model(vision_options)
        if saved_model in vision_options:
            return saved_model
        provider = provider or self.get_active_ai_provider_settings()
        model = str((provider or {}).get("model", "") or "").strip()
        if model in vision_options:
            return model
        if vision_options:
            return self.get_video_copywriting_jiying_default_vision_model(
                vision_options
            ) or config.choose_fastest_video_copywriting_vision_model(vision_options)
        return ""

    def resolve_ai_runtime_model(self, selected_model=None, provider=None):
        model = str(selected_model or "").strip()
        if config.is_real_ai_model_option(model):
            return model
        provider = provider or self.get_active_ai_provider_settings()
        model = str(provider.get("model", "") or "").strip()
        if config.is_real_ai_model_option(model):
            return model
        for option in config.split_internal_model_options((provider or {}).get("model_options", [])):
            if config.is_real_ai_model_option(option):
                return option
        return ""
