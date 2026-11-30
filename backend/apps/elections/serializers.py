from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from apps.accounts.models import Membership
from apps.accounts.validators import CleanCharField

from .models import Election, Invite, Option

YES_NO_OPTIONS = ["Yes", "No", "Abstain"]


class OptionSerializer(serializers.ModelSerializer):
    label = CleanCharField(min_length=1, max_length=120)
    description = CleanCharField(max_length=300, required=False, allow_blank=True)

    class Meta:
        model = Option
        fields = ["id", "label", "description"]
        read_only_fields = ["id"]


class ElectionSummarySerializer(serializers.ModelSerializer):
    club_name = serializers.CharField(source="club.name", read_only=True)
    phase = serializers.CharField(read_only=True)
    results_visible = serializers.SerializerMethodField()

    class Meta:
        model = Election
        fields = ["id", "title", "description", "kind", "method", "max_choices", "starts_at",
                  "ends_at", "results_visibility", "results_released", "chart_type", "status",
                  "phase", "club_name", "results_visible"]

    def get_results_visible(self, obj):
        return obj.results_visible()


class ElectionDetailSerializer(ElectionSummarySerializer):
    options = OptionSerializer(many=True, read_only=True)
    voter_ids = serializers.SerializerMethodField()
    turnout = serializers.SerializerMethodField()

    class Meta(ElectionSummarySerializer.Meta):
        fields = ElectionSummarySerializer.Meta.fields + ["options", "voter_ids", "turnout"]

    def get_voter_ids(self, obj):
        return list(obj.eligible_voters.values_list("id", flat=True))

    def get_turnout(self, obj):
        invited = obj.invites.exclude(status=Invite.Status.REVOKED).count()
        voted = obj.invites.filter(status=Invite.Status.USED).count()
        return {"invited": invited, "voted": voted,
                "eligible": obj.eligible_voters.count()}


class ElectionWriteSerializer(serializers.ModelSerializer):
    """Create / edit a draft election. Every field is validated server-side."""

    title = CleanCharField(min_length=3, max_length=150)
    description = CleanCharField(max_length=2000, required=False, allow_blank=True,
                                 multiline=True)
    options = OptionSerializer(many=True, required=False)
    voter_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1), max_length=2000, required=False,
    )

    class Meta:
        model = Election
        fields = ["title", "description", "kind", "method", "max_choices", "starts_at",
                  "ends_at", "results_visibility", "chart_type", "options", "voter_ids"]

    def validate(self, attrs):
        instance = self.instance
        get = lambda k: attrs.get(k, getattr(instance, k, None) if instance else None)  # noqa: E731
        starts, ends = get("starts_at"), get("ends_at")
        if not starts or not ends:
            raise serializers.ValidationError("Start and end time are required.")
        if ends <= starts:
            raise serializers.ValidationError({"ends_at": "Must be after the start time."})
        if ends - starts > timedelta(days=60):
            raise serializers.ValidationError({"ends_at": "Voting can last at most 60 days."})
        if ends <= timezone.now():
            raise serializers.ValidationError({"ends_at": "Must be in the future."})

        method = get("method") or Election.Method.PLURALITY
        if attrs.get("kind") == Election.Kind.REFERENDUM or method == Election.Method.YES_NO:
            attrs["method"] = Election.Method.YES_NO
            attrs["options"] = [{"label": label, "description": ""} for label in YES_NO_OPTIONS]
            method = Election.Method.YES_NO

        options = attrs.get("options")
        if options is not None or instance is None:
            options = options or []
            if not 2 <= len(options) <= 20:
                raise serializers.ValidationError({"options": "Provide between 2 and 20 options."})
            labels = [o["label"].casefold() for o in options]
            if len(labels) != len(set(labels)):
                raise serializers.ValidationError({"options": "Option labels must be unique."})

        n_options = len(options) if options is not None else instance.options.count()
        max_choices = get("max_choices") or 1
        if method == Election.Method.APPROVAL:
            if not 1 <= max_choices <= n_options:
                raise serializers.ValidationError(
                    {"max_choices": f"Must be between 1 and {n_options}."})
        else:
            attrs["max_choices"] = 1

        voter_ids = attrs.get("voter_ids")
        if voter_ids is not None:
            club = self.context["club"]
            allowed = set(Membership.objects.filter(
                club=club, is_voting_member=True, user__is_active=True, user_id__in=voter_ids,
            ).values_list("user_id", flat=True))
            unknown = set(voter_ids) - allowed
            if unknown:
                # Prevents a club from inviting people who are not its voting members.
                raise serializers.ValidationError(
                    {"voter_ids": "Only your club's voting members can be selected."})
        return attrs

    @transaction.atomic
    def create(self, validated):
        options = validated.pop("options", [])
        voter_ids = validated.pop("voter_ids", [])
        election = Election.objects.create(club=self.context["club"], **validated)
        self._write_options(election, options)
        election.eligible_voters.set(voter_ids)
        return election

    @transaction.atomic
    def update(self, election, validated):
        options = validated.pop("options", None)
        voter_ids = validated.pop("voter_ids", None)
        for key, value in validated.items():
            setattr(election, key, value)
        election.save()
        if options is not None:
            election.options.all().delete()
            self._write_options(election, options)
        if voter_ids is not None:
            election.eligible_voters.set(voter_ids)
        return election

    @staticmethod
    def _write_options(election, options):
        Option.objects.bulk_create([
            Option(election=election, label=o["label"], description=o.get("description", ""),
                   position=i)
            for i, o in enumerate(options)
        ])


class VoterAddSerializer(serializers.Serializer):
    user_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1), min_length=1, max_length=2000,
    )


class TokenSerializer(serializers.Serializer):
    token = serializers.CharField(min_length=20, max_length=100)


class CodeSerializer(TokenSerializer):
    code = serializers.CharField(min_length=4, max_length=20)


class CastSerializer(CodeSerializer):
    selection = serializers.ListField(
        child=serializers.IntegerField(min_value=1), min_length=1, max_length=20,
    )


class ReceiptSerializer(serializers.Serializer):
    receipt = serializers.CharField(min_length=10, max_length=40)
