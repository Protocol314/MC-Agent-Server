# Social preview

[og.jpg](og.jpg) is the 1280 x 640 JPEG used by the main README. The title spans the valley just above the image midpoint so it stays readable in small link previews.

The built-in OpenAI image generation tool resized and repositioned the title over the existing artwork. The image was exported as an opaque JPEG.

For repository link cards, upload the JPEG under **Settings > Social preview > Edit**.
A Git commit alone does not select it. See [GitHub's preview instructions](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/customizing-your-repositorys-social-media-preview).

## Final edit prompt

```text
Edit this 2:1 social preview. Change only the scale and position of the title. Remove the current small title at the very top completely, restore just the natural sky in its place. Put the title "MC Agent Server" on ONE LINE very large across the scene. Its center should be at x=50% y=41% of the entire canvas, slightly ABOVE the middle of the picture, OVER the forested mountains and blue code mountains. The top third of sky and the mountain peak must be clear of text. Do NOT align the title to the top. It should span 84% of the entire image width, almost double the previous size. Use bold extra-heavy bright white geometric sans serif letters with a clean dark navy offset drop shadow and a soft dark halo behind the letters so they are extremely clear at tiny thumbnail sizes. No panel or banner. Spell exactly "MC Agent Server", keep the mixed case. This is the only heading. No other words, logos or icons.
Preserve the exact framing and background of the supplied artwork. Keep the wide sunset landscape on the left and binary terrain on the right, with matching river, mountains, trees, waterfalls, grass cubes, numbers and floating terminal agent markers with light beams. Preserve their positions and the vivid colors, except for parts directly covered by the enlarged title. Do not introduce new elements.
```
