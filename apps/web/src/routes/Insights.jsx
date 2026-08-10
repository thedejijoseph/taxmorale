import PredictionForm from '../components/PredictionForm.jsx'

export default function Insights() {
  return (
    <article className="stack">
      <section>
        <h1>Try the model</h1>
        <p className="lede">
          Answer as a respondent might and see what the model predicts. Choose a
          state to set the location — the model works at zone level, so results
          are the same for any state in the same zone. Every input shows how much
          weight the model gives it; anything you leave alone uses a typical
          answer from the survey.
        </p>
      </section>

      <section>
        <PredictionForm />
      </section>
    </article>
  )
}
